"""W67 (``docs/en/development/plans/plan-w67-limits-near-freezing.md``, "The form"): the tab "Rooms
and limits", in both flows — which rooms it offers, which it ticks, what it stores, and what it
does with input that is wrong, missing or mixed up.

Written from the plan, not from the code. The tab comes right after "Control mode" where the hold
is stored as on. Two lists of ticks: the rooms too small to heat alone (W66's list, moved), and
"ignore the limits below 7 °C", all ticked at first. Stored is what **differs**: the second list
as the rooms that keep the limits, the unticked ones, and only where it differs from what is
stored. A room VT hands over between the form and its answer never becomes an exception.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
import math
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from . import control_chain
from .guard_support import (
    HOLD_AND_ALARM,
    START,
    STOP,
    SWITCH,
    WAIT,
    abort_open,
    asks_decider,
    fields_of,
    issue,
    running,
    stored,
    try_mode,
    with_guard,
)
from .harness import FakeZones
from .room_limits_support import (
    FROST_KEPT,
    FROST_ROOMS,
    NEVER,
    SMALL_ROOMS,
    STEP,
    house,
    limits_shown,
    limits_stored,
    menu_of,
    names_of,
    offered_of,
    open_limits,
    relay_room,
    remove_room,
    rename_room,
    repairs,
    try_limits,
)
from .test_control import (  # the rig fixture comes with them
    STRAIGHT_CIRCUIT,
    Rig,
    add_current_entry,
    options,
    rig,  # noqa: F401
    set_up,
    without_control,
)
from .test_valve_guard_settings import plain_room, setup_mode_form

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

HOLD = {SWITCH: True}


def unchanged(rig: Rig) -> dict[str, Any]:
    """The whole options, to compare a save with."""
    assert rig.entry is not None
    return copy.deepcopy(dict(rig.entry.options))


# --- the tab in the menu --------------------------------------------------------------------------


@pytest.mark.parametrize("level", ["simple", "advanced"])
async def test_the_tab_comes_right_after_control_mode_where_the_hold_is_stored(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, level: str
) -> None:
    house(rig, monkeypatch)
    entry_options = with_guard(options(rig.zones) | {"level": level}, **HOLD)
    await set_up(rig, add_current_entry(rig, entry_options))
    menu = await menu_of(rig)
    assert STEP in menu
    assert menu.index(STEP) == menu.index("mode") + 1


@pytest.mark.parametrize("stored_hold", [False, None], ids=["alarm only", "never chosen"])
async def test_the_tab_is_hidden_with_alarm_only_or_no_hold_yet(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, stored_hold: Any
) -> None:
    house(rig, monkeypatch)
    await running(rig, **({} if stored_hold is None else {SWITCH: stored_hold}))
    assert STEP not in await menu_of(rig)


async def test_the_tab_follows_the_hold_chosen_in_control_mode(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Switched on, it appears; switched off, it goes, and what it stored stays for next time."""
    _, bath = house(rig, monkeypatch)
    await running(rig)
    assert STEP not in await menu_of(rig)
    assert (await try_mode(rig, **{SWITCH: True})).saved
    assert STEP in await menu_of(rig)
    assert (await try_limits(rig, **{SMALL_ROOMS: [bath]})).saved
    assert (await try_mode(rig, **{SWITCH: False})).saved
    assert STEP not in await menu_of(rig)
    assert limits_stored(rig) == {SMALL_ROOMS: [bath]}
    assert (await try_mode(rig, **{SWITCH: True})).saved
    assert limits_stored(rig) == {SMALL_ROOMS: [bath]}
    assert (await limits_shown(rig))[SMALL_ROOMS]["ticked"] == [bath]


async def test_monitoring_only_has_no_tab_and_keeps_what_is_stored_unjudged(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No control mode: nothing to hold. A list stored beside it, garbage too, is kept as it is."""
    house(rig, monkeypatch)
    bad = {"control": {SWITCH: True, SMALL_ROOMS: 7, FROST_KEPT: "garage"}}
    entry = add_current_entry(rig, without_control(options(rig.zones)) | bad)
    await set_up(rig, entry)
    assert STEP not in await menu_of(rig)
    assert (await try_mode(rig, control_mode="monitor")).saved
    assert repr(dict(entry.options["control"])) == repr(bad["control"])
    assert issue(rig) is None


async def test_an_older_vt_shows_the_tab_only_where_the_hold_is_stored_as_on(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same rule as the limit's own: a stored hold goes on acting with VT 13, so its rooms can
    be seen and changed; with no hold there is none."""
    _, bath = house(rig, monkeypatch)
    asks_decider(monkeypatch, False)
    await running(rig, **HOLD)
    assert STEP in await menu_of(rig)
    assert (await try_limits(rig, **{SMALL_ROOMS: [bath]})).saved
    assert limits_stored(rig) == {SMALL_ROOMS: [bath]}
    assert (await try_mode(rig, **{SWITCH: False})).saved
    assert STEP not in await menu_of(rig)


# --- what the two lists offer and tick ------------------------------------------------------------


async def test_the_two_lists_offer_the_rooms_by_their_names_sorted_and_all_are_ticked_at_first(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    living, bath = house(rig, monkeypatch)
    wc = relay_room(rig, "wc")
    await running(rig, **HOLD)
    form = await open_limits(rig)
    names = fields_of(form)
    assert names.index(SMALL_ROOMS) < names.index(FROST_ROOMS)
    abort_open(rig)
    shown = await limits_shown(rig)
    for field in (SMALL_ROOMS, FROST_ROOMS):
        labels = list(shown[field]["offered"].values())
        assert labels == sorted(labels), field
        assert set(shown[field]["offered"]) == {living, bath, wc}, field
    by_name = dict(zip(names_of(rig, "living", "bath", "wc"), (living, bath, wc), strict=True))
    assert {v: k for k, v in shown[FROST_ROOMS]["offered"].items()} == by_name
    assert set(shown[FROST_ROOMS]["ticked"]) == {living, bath, wc}  # every room at first
    assert not shown[SMALL_ROOMS]["ticked"]  # no room is marked at first
    assert limits_stored(rig) == {}


async def test_the_frost_list_offers_a_plain_room_too_the_small_list_only_rooms_that_tell(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    living, bath = house(rig, monkeypatch)
    # A room on a plain thermostat head: VT knows nothing of its valves.
    office = rig.zones.add("office", hvac_action="idle")
    rig.zones.configure("office", thermostat_type="thermostat_over_climate")
    await running(rig, **HOLD)
    shown = await limits_shown(rig)
    assert {living, bath} <= set(shown[SMALL_ROOMS]["offered"])
    assert office not in shown[SMALL_ROOMS]["offered"]
    assert {living, bath, office} <= set(shown[FROST_ROOMS]["offered"])


async def test_with_no_room_that_tells_the_small_list_is_not_shown_and_the_frost_list_is(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    plain_room(rig)
    await running(rig, **HOLD)
    shown = await limits_shown(rig)
    assert SMALL_ROOMS not in shown
    assert rig.zones.entities["bath"] in shown[FROST_ROOMS]["offered"]


async def test_a_room_outside_the_boiler_is_offered_in_neither_list(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    living, bath = house(rig, monkeypatch)
    stairs = relay_room(rig, "stairs")
    circuit = STRAIGHT_CIRCUIT | {"outside_boiler": [stairs]}
    entry_options = options(rig.zones) | {"circuits": [circuit]}
    await set_up(rig, add_current_entry(rig, with_guard(entry_options, **HOLD)))
    shown = await limits_shown(rig)
    for field in (SMALL_ROOMS, FROST_ROOMS):
        assert set(shown[field]["offered"]) == {living, bath}, field
    tried = await try_limits(rig, **{SMALL_ROOMS: [stairs]})
    assert not tried.saved
    assert SMALL_ROOMS in tried.refused_on
    tried = await try_limits(rig, **{FROST_ROOMS: [living, stairs]})
    assert not tried.saved
    assert FROST_ROOMS in tried.refused_on
    assert limits_stored(rig) == {}


async def test_a_room_marked_small_that_vt_no_longer_has_is_offered_under_its_entity_id(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    living, bath = house(rig, monkeypatch)
    wc = relay_room(rig, "wc")
    await running(rig, **HOLD, **{SMALL_ROOMS: [bath, wc]})
    assert await remove_room(rig, "wc") == wc
    shown = (await limits_shown(rig))[SMALL_ROOMS]
    assert shown["offered"][wc] == wc  # no name left to show: its entity ID
    assert set(shown["offered"]) == {living, bath, wc}
    assert set(shown["ticked"]) == {bath, wc}
    assert (await try_limits(rig, **{SMALL_ROOMS: [bath]})).saved
    assert limits_stored(rig)[SMALL_ROOMS] == [bath]
    assert wc not in (await limits_shown(rig))[SMALL_ROOMS]["offered"]


async def test_the_exceptions_are_unticked_and_one_vt_does_not_hand_over_is_not_shown(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    living, bath = house(rig, monkeypatch)
    await running(rig, **HOLD, **{FROST_KEPT: [bath, "climate.gone"]})
    shown = (await limits_shown(rig))[FROST_ROOMS]
    assert set(shown["offered"]) == {living, bath}  # the one VT does not name is not shown
    assert shown["ticked"] == [living]


# --- what a save stores ---------------------------------------------------------------------------


async def test_a_room_unticked_is_stored_as_one_that_keeps_the_limits_and_ticked_again_is_not(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    living, bath = house(rig, monkeypatch)
    entry = await running(rig, **HOLD)
    assert (await try_limits(rig, **{FROST_ROOMS: [living]})).saved
    assert limits_stored(rig) == {FROST_KEPT: [bath]}
    assert (await limits_shown(rig))[FROST_ROOMS]["ticked"] == [living]
    guard = entry.runtime_data.config.control.loop.control.valve_guard
    assert guard.frost_kept == (bath,)
    assert (await try_limits(rig, **{FROST_ROOMS: [living, bath]})).saved
    # Written as it is now, an empty list: a list stored is an answer, and it changed.
    assert limits_stored(rig) == {FROST_KEPT: []}
    assert set((await limits_shown(rig))[FROST_ROOMS]["ticked"]) == {living, bath}
    assert entry.runtime_data.config.control.loop.control.valve_guard.frost_kept == ()


async def test_no_room_unticked_where_nothing_is_stored_writes_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    house(rig, monkeypatch)
    await running(rig, **HOLD)
    before = unchanged(rig)
    assert (await try_limits(rig)).saved
    assert unchanged(rig) == before
    assert limits_stored(rig) == {}


async def test_every_room_unticked_keeps_the_limits_everywhere(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Allowed: the user asks for no lifting at all. Every room is then an exception, and the
    field's own box does not insist on a tick."""
    living, bath = house(rig, monkeypatch)
    await running(rig, **HOLD)
    assert (await try_limits(rig, **{FROST_ROOMS: []})).saved
    assert set(limits_stored(rig)[FROST_KEPT]) == {living, bath}
    assert (await limits_shown(rig))[FROST_ROOMS]["ticked"] == []


@pytest.mark.parametrize(
    "kept",
    [
        {},
        {FROST_KEPT: []},
        {FROST_KEPT: ("bath",)},
        {SMALL_ROOMS: ("bath",)},
        {SMALL_ROOMS: ("bath",), FROST_KEPT: ("living",)},
        {SMALL_ROOMS: ("bath", "wc")},  # not in the order of the names
    ],
    ids=repr,
)
async def test_the_form_saved_unchanged_writes_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, kept: dict[str, Any]
) -> None:
    house(rig, monkeypatch)
    relay_room(rig, "wc")
    keys = {
        key: [rig.zones.entities[room] for room in rooms] if isinstance(rooms, tuple) else rooms
        for key, rooms in kept.items()
    }
    numbers = {START: 60, STOP: 30, WAIT: 5, "valve_guard_opening_min": 3}
    await running(rig, **HOLD, **numbers, **keys)
    before = unchanged(rig)
    for _ in range(2):
        assert (await try_limits(rig)).saved
        assert unchanged(rig) == before


async def test_a_mixed_up_answer_marks_a_room_small_and_keeps_its_limits_both_stored(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The lists are independent: a room may be small and keep the limits near freezing too."""
    living, bath = house(rig, monkeypatch)
    await running(rig, **HOLD)
    assert (await try_limits(rig, **{SMALL_ROOMS: [bath], FROST_ROOMS: [living]})).saved
    assert limits_stored(rig) == {SMALL_ROOMS: [bath], FROST_KEPT: [bath]}


async def test_the_frost_list_leaves_the_other_settings_of_control_as_they_were(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    living, _bath = house(rig, monkeypatch)
    numbers = {START: 60, STOP: 30, WAIT: 5}
    await running(rig, **HOLD, **numbers)
    before = unchanged(rig)
    assert (await try_limits(rig, **{FROST_ROOMS: [living]})).saved
    after = unchanged(rig)
    assert after["control"].pop(FROST_KEPT)
    assert after == before
    assert {k: stored(rig)[k] for k in (SWITCH, START, STOP, WAIT)} == {SWITCH: True, **numbers}


async def test_the_old_tick_of_w66_is_no_longer_read_nor_shown_and_stays_as_stored(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing of W61 or W66 is released: no migration. A stored ``valve_guard_small_frost`` is
    left where it is, and neither form shows it."""
    _, bath = house(rig, monkeypatch)
    old = "valve_guard_small_frost"
    entry = await running(rig, **HOLD, **{SMALL_ROOMS: [bath], old: False})
    assert old not in fields_of(await open_limits(rig))
    abort_open(rig)
    assert (await try_limits(rig)).saved
    assert entry.options["control"][old] is False
    assert limits_stored(rig) == {SMALL_ROOMS: [bath]}  # nothing of it became an exception


# --- the room that comes and goes between the form and its answer ---------------------------------


async def test_a_room_vt_hands_over_between_the_form_and_its_answer_never_becomes_an_exception(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The form did not offer it, so the answer does not tick it; it must not read as unticked."""
    living, bath = house(rig, monkeypatch)
    entry = await running(rig, **HOLD)
    manager = rig.hass.config_entries.options
    form = await open_limits(rig)
    cellar = relay_room(rig, "cellar")
    sent = control_chain.form_values(form)
    assert set(sent[FROST_ROOMS]) == {living, bath}
    result = await manager.async_configure(form["flow_id"], sent)
    done = await manager.async_configure(result["flow_id"], {"next_step_id": "save"})
    assert done["type"].value == "create_entry"
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert FROST_KEPT not in entry.options["control"]
    assert cellar in (await limits_shown(rig))[FROST_ROOMS]["ticked"]


async def test_a_room_vt_takes_away_between_the_form_and_its_answer_breaks_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    living, bath = house(rig, monkeypatch)
    entry = await running(rig, **HOLD)
    manager = rig.hass.config_entries.options
    form = await open_limits(rig)
    await remove_room(rig, "bath")
    result = await manager.async_configure(form["flow_id"], control_chain.form_values(form))
    assert result["type"].value == "menu"
    done = await manager.async_configure(result["flow_id"], {"next_step_id": "save"})
    assert done["type"].value == "create_entry"
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert living in (await limits_shown(rig))[FROST_ROOMS]["ticked"]
    assert bath not in entry.options["control"].get(FROST_KEPT, [])


async def test_a_stored_exception_vt_does_not_hand_over_now_is_kept_by_a_save(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The garage is named by VT later (a reload): its exception must still be there."""
    living, bath = house(rig, monkeypatch)
    await running(rig, **HOLD, **{FROST_KEPT: ["climate.not_handed_over_now"]})
    assert (await try_limits(rig, **{FROST_ROOMS: [living]})).saved
    assert set(limits_stored(rig)[FROST_KEPT]) == {bath, "climate.not_handed_over_now"}
    assert (await try_limits(rig, **{FROST_ROOMS: [living, bath]})).saved
    assert limits_stored(rig)[FROST_KEPT] == ["climate.not_handed_over_now"]


async def test_a_stored_exception_survives_a_reload_of_vt_that_names_no_room(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, bath = house(rig, monkeypatch)
    await running(rig, **HOLD, **{FROST_KEPT: [bath]})
    rig.zones.withdraw()
    assert (await try_limits(rig)).saved
    assert limits_stored(rig) == {FROST_KEPT: [bath]}


# --- no room to offer -----------------------------------------------------------------------------


async def test_while_vt_names_no_room_the_tab_has_no_field_and_saves_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As VT starts or reloads: the form says so in a sentence; confirming it changes nothing —
    also with lists stored."""
    living, _bath = house(rig, monkeypatch)
    await running(rig, **HOLD, **{FROST_KEPT: [living]})
    rig.zones.withdraw()
    before = unchanged(rig)
    form = await open_limits(rig)
    assert fields_of(form) == []
    # the sentence ("Versatile Thermostat names no rooms now ...") is put in by its placeholder
    assert form["description_placeholders"]["no_rooms"].strip()
    abort_open(rig)
    assert (await try_limits(rig)).saved
    assert unchanged(rig) == before


async def test_a_stored_small_room_is_still_offered_while_vt_names_no_room(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The small list offers the rooms stored too (until unticked): a reload of VT never drops a
    mark by itself; the frost list, with no room named, is not shown."""
    _, bath = house(rig, monkeypatch)
    await running(rig, **HOLD, **{SMALL_ROOMS: [bath]})
    rig.zones.withdraw()
    form = await open_limits(rig)
    assert fields_of(form) == [SMALL_ROOMS]
    abort_open(rig)
    before = unchanged(rig)
    assert (await try_limits(rig)).saved
    assert unchanged(rig) == before


# --- answers that are wrong, missing or mixed up --------------------------------------------------


@pytest.mark.parametrize("field", [SMALL_ROOMS, FROST_ROOMS])
@pytest.mark.parametrize(
    "answer", ["climate.fake_bath", 7, {"a": 1}, [None], [["x"]], True, math.nan], ids=repr
)
async def test_an_answer_that_is_no_list_of_rooms_stores_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, field: str, answer: Any
) -> None:
    house(rig, monkeypatch)
    await running(rig, **HOLD)
    before = unchanged(rig)
    tried = await try_limits(rig, **{field: answer})
    assert not tried.saved
    assert field in tried.refused_on
    assert unchanged(rig) == before


@pytest.mark.parametrize("field", [SMALL_ROOMS, FROST_ROOMS])
@pytest.mark.parametrize(
    "strange", ["climate.other_maker", "switch.fake_bath_relay_0", "bath", "", "Climate.Fake_Bath"]
)
async def test_an_answer_that_names_a_room_not_offered_is_refused(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, field: str, strange: str
) -> None:
    """A foreign climate, the room's relay in place of its thermostat, a name, a wrong spelling."""
    _living, bath = house(rig, monkeypatch)
    rig.hass.states.async_set("climate.other_maker", "heat")
    await running(rig, **HOLD)
    tried = await try_limits(rig, **{field: [bath, strange]})
    assert not tried.saved
    assert field in tried.refused_on
    assert limits_stored(rig) == {}


@pytest.mark.parametrize(
    "garbage",
    ["garage", 7, True, {"climate.fake_bath": True}, [None, 7, ""], math.nan],
    ids=repr,
)
async def test_a_stored_exception_list_that_cannot_be_used_is_shown_as_every_room_ticked(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, garbage: Any
) -> None:
    """No crash, and nothing becomes an exception: the limit does not go out of use for it."""
    living, bath = house(rig, monkeypatch)
    await running(rig, **HOLD, **{FROST_KEPT: garbage})
    shown = (await limits_shown(rig))[FROST_ROOMS]
    assert set(shown["ticked"]) == {living, bath}
    before = unchanged(rig)
    assert (await try_limits(rig)).saved
    assert unchanged(rig) == before
    assert (await try_limits(rig, **{FROST_ROOMS: [living]})).saved
    assert limits_stored(rig)[FROST_KEPT] == [bath]


@pytest.mark.parametrize(
    "garbage", ["climate.fake_bath", 7, True, {"climate.fake_bath": True}, [None, 7, ""]], ids=repr
)
async def test_a_stored_small_list_that_cannot_be_used_is_shown_as_none_marked(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, garbage: Any
) -> None:
    _, bath = house(rig, monkeypatch)
    await running(rig, **HOLD, **{SMALL_ROOMS: garbage})
    assert not (await limits_shown(rig))[SMALL_ROOMS]["ticked"]
    assert (await try_limits(rig)).saved
    assert (await try_limits(rig, **{SMALL_ROOMS: [bath]})).saved
    assert limits_stored(rig)[SMALL_ROOMS] == [bath]


@pytest.mark.parametrize(
    "odd",
    [
        "",
        "  ",
        "Bathroom",
        "Climate.Fake_Bath",
        " climate.fake_bath ",
        "climate.fake__bath",
        7,
        None,
    ],
    ids=repr,
)
@pytest.mark.parametrize("key", [SMALL_ROOMS, FROST_KEPT])
async def test_an_entry_that_names_no_room_beside_a_good_one_is_left_as_stored(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, key: str, odd: Any
) -> None:
    """The good entry is shown alone; the form taken as it stands writes nothing, and a change of
    anything else is taken too."""
    living, bath = house(rig, monkeypatch)
    await running(rig, **HOLD, **{key: [odd, bath]})
    shown = await limits_shown(rig)
    if key == SMALL_ROOMS:
        assert shown[SMALL_ROOMS]["ticked"] == [bath]
    else:
        assert shown[FROST_ROOMS]["ticked"] == [living]
    before = unchanged(rig)
    assert (await try_limits(rig)).saved
    assert unchanged(rig) == before
    assert (await try_mode(rig, **{WAIT: 7})).saved
    assert stored(rig)[WAIT] == 7
    assert limits_stored(rig)[key] == [odd, bath]


@pytest.mark.parametrize("key", [SMALL_ROOMS, FROST_KEPT])
async def test_the_same_room_twice_in_a_stored_list_is_shown_once_and_left_alone(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, key: str
) -> None:
    _living, bath = house(rig, monkeypatch)
    await running(rig, **HOLD, **{key: [bath, bath]})
    shown = await limits_shown(rig)
    ticked = shown[SMALL_ROOMS]["ticked"] if key == SMALL_ROOMS else shown[FROST_ROOMS]["ticked"]
    assert ticked.count(bath) == (1 if key == SMALL_ROOMS else 0)
    before = unchanged(rig)
    assert (await try_limits(rig)).saved
    assert unchanged(rig) == before


async def test_a_room_that_is_gone_from_an_exception_list_raises_no_repair_and_is_kept(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An exception for a room that is gone does nothing, so it asks the user for nothing."""
    _, bath = house(rig, monkeypatch)
    wc = relay_room(rig, "wc")
    await running(rig, **HOLD, **{FROST_KEPT: [wc], SMALL_ROOMS: [bath]})
    before = repairs(rig)
    await remove_room(rig, "wc")
    assert repairs(rig) == before
    assert not [issue for issue in repairs(rig) if FROST_KEPT in issue or "frost" in issue]
    assert limits_stored(rig)[FROST_KEPT] == [wc]


async def test_a_room_of_the_exception_list_renamed_is_followed_while_the_hold_is_on(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    living, bath = house(rig, monkeypatch)
    await running(rig, **HOLD, **{FROST_KEPT: [bath]})
    await rename_room(rig, "bath", "climate.bathroom_new")
    assert limits_stored(rig)[FROST_KEPT] == ["climate.bathroom_new"]
    shown = (await limits_shown(rig))[FROST_ROOMS]
    assert shown["ticked"] == [living]
    assert "climate.bathroom_new" in shown["offered"]


# --- W66's refusal, moved with its list -----------------------------------------------------------


async def refused_on_the_list(rig: Rig, **answers: Any) -> None:
    """The answer is refused on the list's own field alone, and nothing is written."""
    before = unchanged(rig)
    tried = await try_limits(rig, **answers)
    assert not tried.saved
    assert tried.result["errors"] == {SMALL_ROOMS: NEVER}
    assert unchanged(rig) == before


async def test_every_room_that_tells_marked_is_refused_on_the_list(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    living, bath = house(rig, monkeypatch)
    await running(rig, **HOLD)
    await refused_on_the_list(rig, **{SMALL_ROOMS: [living, bath]})
    assert (await try_limits(rig, **{SMALL_ROOMS: [bath]})).saved
    await refused_on_the_list(rig, **{SMALL_ROOMS: [living, bath]})


async def test_others_that_never_tell_their_opening_are_no_rooms_to_wait_for(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The living room has no valve VT knows of: the bathroom would wait for ever."""
    asks_decider(monkeypatch, True)
    bath = relay_room(rig)
    await running(rig, **HOLD)
    await refused_on_the_list(rig, **{SMALL_ROOMS: [bath]})
    rig.zones.give_valves("living", [40], kind="over_valve")
    assert (await try_limits(rig, **{SMALL_ROOMS: [bath]})).saved


async def test_a_room_outside_the_boiler_is_no_room_to_wait_for(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    bath, stairs = relay_room(rig), relay_room(rig, "stairs")
    circuit = STRAIGHT_CIRCUIT | {"outside_boiler": [stairs]}
    entry_options = options(rig.zones) | {"circuits": [circuit]}
    await set_up(rig, add_current_entry(rig, with_guard(entry_options, **HOLD)))
    await refused_on_the_list(rig, **{SMALL_ROOMS: [bath]})


async def test_control_mode_judges_the_list_no_more(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A hold switched on beside a stored list that leaves no other room is harmless: no mark
    counts then. The tab refuses such a list when it is answered, "Control mode" never."""
    asks_decider(monkeypatch, True)
    bath = relay_room(rig)
    await running(rig, **{SWITCH: False, SMALL_ROOMS: [bath]})
    tried = await try_mode(rig, **{SWITCH: True})
    assert tried.saved
    assert stored(rig)[SWITCH] is True
    assert limits_stored(rig) == {SMALL_ROOMS: [bath]}
    assert (await try_mode(rig, **{WAIT: 7})).saved


async def test_todays_refusals_come_first_in_control_mode(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    house(rig, monkeypatch)
    await running(rig, **HOLD)
    tried = await try_mode(rig, **{STOP: 45})
    assert not tried.saved
    assert set(tried.result["errors"]) <= {START, STOP}
    assert limits_stored(rig) == {}


# --- control mode has neither of W66's two fields -------------------------------------------------


async def test_control_mode_no_longer_shows_the_small_list_or_the_tick(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, bath = house(rig, monkeypatch)
    await running(rig, **HOLD, **{SMALL_ROOMS: [bath], "valve_guard_small_frost": False})
    manager = rig.hass.config_entries.options
    menu = await manager.async_init(rig.entry.entry_id if rig.entry else "")
    form = await manager.async_configure(menu["flow_id"], {"next_step_id": "mode"})
    names = fields_of(form)
    assert SWITCH in names
    assert not {SMALL_ROOMS, FROST_ROOMS, "valve_guard_small_frost"} & set(names)
    for placeholder in ("small_frost", "small_release"):
        assert placeholder not in (form.get("description_placeholders") or {})
    abort_open(rig)


# --- the words on the form ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("imperial", "below", "over"), [(False, "7 °C", "9 °C"), (True, "44.6 °F", "48.2 °F")]
)
async def test_the_tabs_words_give_both_temperatures_in_the_users_unit(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, imperial: bool, below: str, over: str
) -> None:
    house(rig, monkeypatch)
    if imperial:
        rig.hass.config.units = US_CUSTOMARY_SYSTEM
    await running(rig, **HOLD)
    form = await open_limits(rig)
    given = form["description_placeholders"]
    assert (given["frost"], given["release"]) == (below, over)
    abort_open(rig)


# --- the setup ------------------------------------------------------------------------------------


async def test_at_setup_the_tab_joins_the_menu_after_control_mode_once_the_hold_is_chosen(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same tab, the same two fields and the same refusal, in the first setup."""
    flow = hass.config_entries.flow
    bath = zones.add("bath", hvac_action="idle")
    zones.give_relays("bath", ["off"])
    form = await setup_mode_form(hass, zones, monkeypatch, asks=True)
    living = zones.entities["living"]
    full = {"control_mode": "full"}
    answer = control_chain.form_values(form) | full | {SWITCH: HOLD_AND_ALARM}
    form = await flow.async_configure(form["flow_id"], answer)
    assert not {SMALL_ROOMS, FROST_ROOMS} & set(fields_of(form))  # neither is a field of this one
    form = await flow.async_configure(form["flow_id"], control_chain.form_values(form) | full)
    assert form["step_id"] == "name"
    form = await flow.async_configure(form["flow_id"], {"name": "Boiler", "level": "advanced"})
    menu = [str(option) for option in form["menu_options"]]
    assert STEP in menu
    assert menu.index(STEP) == menu.index("mode") + 1
    form = await flow.async_configure(form["flow_id"], {"next_step_id": STEP})
    assert form["step_id"] == STEP
    assert {SMALL_ROOMS, FROST_ROOMS} <= set(fields_of(form))
    assert set(offered_of(form, FROST_ROOMS)) == {living, bath}
    answer = control_chain.form_values(form) | {SMALL_ROOMS: [living, bath]}
    form = await flow.async_configure(form["flow_id"], answer)
    assert form["errors"] == {SMALL_ROOMS: NEVER}
    answer = control_chain.form_values(form) | {SMALL_ROOMS: [bath], FROST_ROOMS: [living]}
    form = await flow.async_configure(form["flow_id"], answer)
    assert form["type"].value == "menu"
    flow.async_abort(form["flow_id"])


async def test_at_setup_the_tab_is_not_in_the_menu_with_alarm_only(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    flow = hass.config_entries.flow
    form = await setup_mode_form(hass, zones, monkeypatch, asks=True)
    full = {"control_mode": "full"}
    form = await flow.async_configure(form["flow_id"], control_chain.form_values(form) | full)
    form = await flow.async_configure(form["flow_id"], {"name": "Boiler", "level": "advanced"})
    assert STEP not in [str(option) for option in form["menu_options"]]
    flow.async_abort(form["flow_id"])


# --- two rooms of one name (U18) ------------------------------------------------------------------


async def test_two_rooms_of_one_name_are_told_apart_by_their_entity_id_in_both_lists(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """U18, C13: two thermostats VT names alike are each shown as "name (entity ID)" on both
    lists, the two labels differ, a room of another name keeps its name alone; unticking one of
    the two stores that one only."""
    living, bath = house(rig, monkeypatch)
    wc = relay_room(rig, "wc")
    rig.zones.thermostats["living"].name = "Living room"
    rig.zones.thermostats["bath"].name = "Living room"
    rig.zones.thermostats["wc"].name = "Toilet"
    await running(rig, **HOLD)
    shown = await limits_shown(rig)
    for field in (SMALL_ROOMS, FROST_ROOMS):
        labels = shown[field]["offered"]
        assert set(labels) == {living, bath, wc}, field
        assert labels[living] == f"Living room ({living})", field
        assert labels[bath] == f"Living room ({bath})", field
        assert labels[wc] == "Toilet", field
        assert len(set(labels.values())) == 3, field
    assert (await try_limits(rig, **{FROST_ROOMS: [living, wc]})).saved
    assert limits_stored(rig) == {FROST_KEPT: [bath]}
    assert (await try_limits(rig, **{SMALL_ROOMS: [living]})).saved
    assert limits_stored(rig)[SMALL_ROOMS] == [living]
    assert limits_stored(rig)[FROST_KEPT] == [bath]
    shown = await limits_shown(rig)
    assert shown[SMALL_ROOMS]["ticked"] == [living]
    assert set(shown[FROST_ROOMS]["ticked"]) == {living, wc}


async def test_a_name_that_two_rooms_share_only_by_case_is_not_taken_for_one(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two rooms named alike but for their capitals have two names: both are offered, neither is
    lost, and the two are never given one label."""
    living, bath = house(rig, monkeypatch)
    rig.zones.thermostats["living"].name = "Hall"
    rig.zones.thermostats["bath"].name = "hall"
    await running(rig, **HOLD)
    labels = (await limits_shown(rig))[FROST_ROOMS]["offered"]
    assert set(labels) == {living, bath}
    assert labels[living] != labels[bath]


# --- a room renamed while the hold is off (suspicion 4) -------------------------------------------


async def test_a_room_renamed_while_the_hold_is_off_is_not_followed_in_the_hidden_lists(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What happens today, by design (W67: a list that is hidden is not followed): the lists are
    stored, "alarm only" is chosen, both rooms get other entity IDs, and the hold is chosen again.
    Nothing was followed, so the lists still name the old IDs: the room that was kept out of the
    lifting near freezing lifts the limits again, the room marked too small is no longer marked,
    and the tab offers the old IDs beside the new ones, ticked as stored. Control reads the same
    from its settings. A change of this would be seen here."""
    living, bath = house(rig, monkeypatch)
    entry = await running(rig, **HOLD, **{SMALL_ROOMS: [bath], FROST_KEPT: [living]})
    guard = entry.runtime_data.config.control.loop.control.valve_guard
    assert (guard.small_rooms, guard.frost_kept) == ((bath,), (living,))
    assert (await try_mode(rig, **{SWITCH: False})).saved
    await rename_room(rig, "living", "climate.living_new")
    await rename_room(rig, "bath", "climate.bathroom_new")
    assert limits_stored(rig) == {SMALL_ROOMS: [bath], FROST_KEPT: [living]}  # not followed
    assert (await try_mode(rig, **{SWITCH: True})).saved
    assert limits_stored(rig) == {SMALL_ROOMS: [bath], FROST_KEPT: [living]}
    shown = await limits_shown(rig)
    assert {"climate.living_new", "climate.bathroom_new"} <= set(shown[FROST_ROOMS]["offered"])
    assert "climate.living_new" in shown[FROST_ROOMS]["ticked"]  # lifts the limits again
    assert "climate.bathroom_new" in shown[FROST_ROOMS]["ticked"]
    assert "climate.bathroom_new" not in shown[SMALL_ROOMS]["ticked"]  # no longer marked
    assert bath in shown[SMALL_ROOMS]["ticked"]  # the old ID, as stored
    guard = entry.runtime_data.config.control.loop.control.valve_guard
    assert (guard.small_rooms, guard.frost_kept) == ((bath,), (living,))
    assert "climate.bathroom_new" not in guard.small_rooms
    assert "climate.living_new" not in guard.frost_kept
