"""W66 (``docs/en/development/plans/plan-w66-small-rooms.md``, "The form"): in "Control mode", under
the limit of open valves, the list of rooms too small to heat alone and the tick near freezing.

Written from the plan, not from the code. The list shows only while heating is held, and offers the
rooms of the boiler that tell how far their valves are open, and those stored; the tick shows once a
room is marked. A list that leaves no unmarked room to wait for is refused on its own field: heating
would never start. A form confirmed unchanged is always taken, and writes nothing.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
import json
import re
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import selector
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
    guard_text,
    issue,
    names_room,
    open_mode,
    running,
    stored,
    try_mode,
    with_guard,
)
from .harness import FakeZones
from .small_rooms_support import (
    NEVER,
    SMALL_FROST,
    SMALL_KEYS,
    SMALL_ROOMS,
    climates,
    remove_room,
    small_stored,
)
from .test_control import (  # the rig fixture comes with them
    STRAIGHT_CIRCUIT,
    Rig,
    add_current_entry,
    options,
    rig,  # noqa: F401
    set_up,
)
from .test_valve_guard_settings import (
    TEXTS,
    but_for_the_mode,
    clean_house,
    notes,
    plain_room,
    setup_mode_form,
    valves,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


def relay_bath(rig: Rig, room: str = "bath") -> str:
    """A room VT switches by one relay, as the one radiator of a small bathroom."""
    entity = rig.zones.add(room, hvac_action="idle")
    rig.zones.give_relays(room, ["off"])
    return entity


def house(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> tuple[str, str]:
    """VT asks a decider; the living room has a valve in percent, the bathroom a relay."""
    asks_decider(monkeypatch, True)
    valves(rig)
    return rig.zones.entities["living"], relay_bath(rig)


def list_of(form: dict[str, Any]) -> selector.EntitySelector:
    """The list's own box on the form."""
    found = [box for marker, box in form["data_schema"].schema.items() if marker == SMALL_ROOMS]
    assert len(found) == 1
    assert isinstance(found[0], selector.EntitySelector)
    return found[0]


async def offered(rig: Rig) -> set[str] | None:
    """The rooms the list offers, ``None`` where it is not shown."""
    form = await open_mode(rig)
    found = None
    if SMALL_ROOMS in fields_of(form):
        box = list_of(form)
        assert box.config["multiple"] is True
        found = set(box.config["include_entities"])
    abort_open(rig)
    return found


async def shown(rig: Rig) -> dict[str, Any]:
    """The two fields as the form shows them (one not shown is absent; an empty one is none)."""
    form = await open_mode(rig)
    values = control_chain.form_values(form)
    found = {key: values.get(key) for key in SMALL_KEYS if key in fields_of(form)}
    abort_open(rig)
    return found


# --- shown and hidden ----------------------------------------------------------------------------


async def test_the_list_offers_the_rooms_that_tell_and_the_tick_waits_for_a_mark(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Under the wait, with nothing picked; a room on a plain head, which never tells its opening,
    is not offered."""
    living, bath = house(rig, monkeypatch)
    rig.zones.add("office", hvac_action="idle")
    rig.zones.configure("office", thermostat_type="thermostat_over_climate")
    await running(rig, **{SWITCH: True})
    form = await open_mode(rig)
    names = fields_of(form)
    assert names.index(SMALL_ROOMS) > names.index(WAIT)
    assert SMALL_FROST not in names
    assert not control_chain.form_values(form).get(SMALL_ROOMS)
    abort_open(rig)
    assert await offered(rig) == {living, bath}


async def test_a_room_marked_brings_the_form_back_with_the_tick_on(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The user sees the tick before he saves."""
    _, bath = house(rig, monkeypatch)
    await running(rig, **{SWITCH: True})
    form = await open_mode(rig)
    answer = control_chain.form_values(form) | {SMALL_ROOMS: [bath]}
    again = await rig.hass.config_entries.options.async_configure(form["flow_id"], answer)
    assert again["step_id"] == "mode"
    assert not again.get("errors")
    names = fields_of(again)
    assert names.index(SMALL_FROST) > names.index(SMALL_ROOMS)
    values = control_chain.form_values(again)
    assert values[SMALL_FROST] is True
    assert values[SMALL_ROOMS] == [bath]
    assert small_stored(rig) == {}
    abort_open(rig)


@pytest.mark.parametrize("choice", [None, False])
async def test_with_alarm_only_neither_is_shown_though_stored(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, choice: Any
) -> None:
    _, bath = house(rig, monkeypatch)
    await running(rig, **{SWITCH: choice, SMALL_ROOMS: [bath], SMALL_FROST: False})
    assert await shown(rig) == {}


async def test_with_an_older_vt_neither_is_shown_and_both_stay(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """VT 13 asks no decider: the limit is not offered, so neither are the two."""
    _, bath = house(rig, monkeypatch)
    asks_decider(monkeypatch, False)
    keys = {SWITCH: False, SMALL_ROOMS: [bath], SMALL_FROST: False}
    entry = await running(rig, **keys)
    before = copy.deepcopy(dict(entry.options))
    assert await shown(rig) == {}
    assert (await try_mode(rig)).saved
    assert but_for_the_mode(entry.options) == but_for_the_mode(before)


async def test_an_older_vt_put_back_over_a_stored_hold_shows_both(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What acts must be seen: the stored hold goes on with VT 13, so its marks show with it, and
    can be changed."""
    living, bath = house(rig, monkeypatch)
    asks_decider(monkeypatch, False)
    await running(rig, **{SWITCH: True, SMALL_ROOMS: [bath], SMALL_FROST: False})
    assert await shown(rig) == {SMALL_ROOMS: [bath], SMALL_FROST: False}
    assert await offered(rig) == {living, bath}
    assert (await try_mode(rig, **{SMALL_FROST: True})).saved
    assert small_stored(rig).get(SMALL_FROST, True) is True


async def test_with_an_older_vt_and_nothing_stored_neither_is_shown(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    house(rig, monkeypatch)
    asks_decider(monkeypatch, False)
    await running(rig)
    assert await shown(rig) == {}
    assert SWITCH not in fields_of(await open_mode(rig))
    abort_open(rig)


async def test_with_no_room_that_tells_the_list_is_not_shown(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A limit stored as on in a house of plain heads: nothing to mark."""
    asks_decider(monkeypatch, True)
    plain_room(rig)
    await running(rig, **{SWITCH: True})
    assert await shown(rig) == {}


async def test_a_room_outside_the_boiler_is_not_offered(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    living, bath = house(rig, monkeypatch)
    stairs = relay_bath(rig, "stairs")
    circuit = STRAIGHT_CIRCUIT | {"outside_boiler": [stairs]}
    entry_options = options(rig.zones) | {"circuits": [circuit]}
    await set_up(rig, add_current_entry(rig, with_guard(entry_options, **{SWITCH: True})))
    assert await offered(rig) == {living, bath}
    tried = await try_mode(rig, **{SMALL_ROOMS: [stairs]})
    assert not tried.saved
    assert SMALL_ROOMS in tried.refused_on
    assert small_stored(rig) == {}


@pytest.mark.parametrize("strange", ["climate.other_maker", "switch.fake_bath_relay_0", "bath"])
async def test_a_climate_that_is_no_room_of_vt_is_refused(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, strange: str
) -> None:
    """A foreign climate, the room's relay in place of its thermostat, a text."""
    _, bath = house(rig, monkeypatch)
    rig.hass.states.async_set("climate.other_maker", "heat")
    await running(rig, **{SWITCH: True})
    tried = await try_mode(rig, **{SMALL_ROOMS: [bath, strange]})
    assert not tried.saved
    assert SMALL_ROOMS in tried.refused_on
    assert small_stored(rig) == {}


@pytest.mark.parametrize("answer", ["climate.fake_bath", 7, {"a": 1}, [None], [["x"]]], ids=repr)
async def test_an_answer_that_is_no_list_of_rooms_stores_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, answer: Any
) -> None:
    house(rig, monkeypatch)
    await running(rig, **{SWITCH: True})
    tried = await try_mode(rig, **{SMALL_ROOMS: answer})
    assert not tried.saved
    assert SMALL_ROOMS in tried.refused_on
    assert small_stored(rig) == {}


async def test_a_stored_room_that_is_gone_is_shown_and_can_be_unpicked(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    living, bath = house(rig, monkeypatch)
    wc = relay_bath(rig, "wc")
    await running(rig, **{SWITCH: True, SMALL_ROOMS: [bath, wc]})
    gone = await remove_room(rig, "wc")
    assert gone == wc
    assert await offered(rig) == {living, bath, wc}
    assert set((await shown(rig))[SMALL_ROOMS]) == {bath, wc}
    assert (await try_mode(rig, **{SMALL_ROOMS: [bath]})).saved
    assert small_stored(rig)[SMALL_ROOMS] == [bath]
    assert await offered(rig) == {living, bath}


@pytest.mark.parametrize(
    "garbage", ["climate.fake_bath", 7, True, {"climate.fake_bath": True}, [None, 7, ""]], ids=repr
)
async def test_a_stored_list_that_cannot_be_used_never_crashes_the_form(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, garbage: Any
) -> None:
    """Shown as nothing picked; the form is taken as it stands, and a room can be marked anew."""
    _, bath = house(rig, monkeypatch)
    await running(rig, **{SWITCH: True, SMALL_ROOMS: garbage, SMALL_FROST: "off"})
    assert not (await shown(rig))[SMALL_ROOMS]
    assert (await try_mode(rig)).saved
    assert (await try_mode(rig, **{SMALL_ROOMS: [bath]})).saved
    assert small_stored(rig)[SMALL_ROOMS] == [bath]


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
async def test_a_form_confirmed_unchanged_beside_an_entry_that_names_no_room_is_saved(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, odd: Any
) -> None:
    """The good entry is shown alone, the form is taken as it stands and nothing is written; a
    change of anything else is taken too."""
    _, bath = house(rig, monkeypatch)
    entry = await running(rig, **{SWITCH: True, SMALL_ROOMS: [odd, bath]})
    assert (await shown(rig))[SMALL_ROOMS] == [bath]
    assert (await try_mode(rig)).saved
    assert small_stored(rig)[SMALL_ROOMS] == [odd, bath]
    guard = entry.runtime_data.config.control.loop.control.valve_guard
    assert guard.small_rooms == (bath,)
    assert (await try_mode(rig, **{WAIT: 7})).saved
    assert stored(rig)[WAIT] == 7


# --- refused: no unmarked room is left to wait for ------------------------------------------------


async def refused_on_the_list(rig: Rig, **answers: Any) -> None:
    """The answer is refused on the list's own field alone, and nothing is written."""
    assert rig.entry is not None
    before = copy.deepcopy(dict(rig.entry.options))
    tried = await try_mode(rig, **answers)
    assert not tried.saved
    assert tried.result["errors"] == {SMALL_ROOMS: NEVER}
    assert dict(rig.entry.options) == before


async def test_every_room_marked_is_refused(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    living, bath = house(rig, monkeypatch)
    await running(rig, **{SWITCH: True})
    await refused_on_the_list(rig, **{SMALL_ROOMS: [living, bath]})
    assert (await try_mode(rig, **{SMALL_ROOMS: [bath]})).saved
    await refused_on_the_list(rig, **{SMALL_ROOMS: [living, bath]})


async def test_others_that_never_tell_their_opening_are_no_rooms_to_wait_for(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The living room has no valve VT knows of: the bathroom would wait for ever."""
    asks_decider(monkeypatch, True)
    bath = relay_bath(rig)
    await running(rig, **{SWITCH: True})
    await refused_on_the_list(rig, **{SMALL_ROOMS: [bath]})
    valves(rig)
    assert (await try_mode(rig, **{SMALL_ROOMS: [bath]})).saved


async def test_a_room_outside_the_boiler_is_no_room_to_wait_for(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It never calls for heat, so a marked room cannot wait for it."""
    asks_decider(monkeypatch, True)
    bath, stairs = relay_bath(rig), relay_bath(rig, "stairs")
    circuit = STRAIGHT_CIRCUIT | {"outside_boiler": [stairs]}
    entry_options = options(rig.zones) | {"circuits": [circuit]}
    await set_up(rig, add_current_entry(rig, with_guard(entry_options, **{SWITCH: True})))
    await refused_on_the_list(rig, **{SMALL_ROOMS: [bath]})


async def test_the_hold_chosen_anew_over_such_a_stored_list_is_refused_on_the_list(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The stored list was hidden with "alarm only"; the other rooms went meanwhile."""
    asks_decider(monkeypatch, True)
    bath = relay_bath(rig)
    await running(rig, **{SWITCH: False, SMALL_ROOMS: [bath]})
    await refused_on_the_list(rig, **{SWITCH: True})
    assert (await try_mode(rig, **{SWITCH: True, SMALL_ROOMS: []})).saved
    assert stored(rig)[SWITCH] is True
    assert not small_stored(rig)[SMALL_ROOMS]


async def test_todays_refusals_come_first(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    living, bath = house(rig, monkeypatch)
    await running(rig, **{SWITCH: True})
    tried = await try_mode(rig, **{STOP: 45, SMALL_ROOMS: [living, bath]})
    assert not tried.saved
    assert set(tried.result["errors"]) <= {START, STOP}
    assert small_stored(rig) == {}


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


# --- taken -------------------------------------------------------------------------------------


@pytest.mark.parametrize("tick", [True, False])
async def test_a_mark_is_stored_and_comes_back_on_the_form(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, tick: bool
) -> None:
    """One unmarked room that tells is enough. The tick left on is not written: nothing stored
    means on."""
    _, bath = house(rig, monkeypatch)
    entry = await running(rig, **{SWITCH: True})
    before = copy.deepcopy(dict(entry.options))
    assert (await try_mode(rig, **{SMALL_ROOMS: [bath], SMALL_FROST: tick})).saved
    expected = {SMALL_ROOMS: [bath]} | ({} if tick else {SMALL_FROST: False})
    assert small_stored(rig) == expected
    assert await shown(rig) == {SMALL_ROOMS: [bath], SMALL_FROST: tick}
    left = but_for_the_mode(entry.options)
    left["control"] = {k: v for k, v in left["control"].items() if k not in SMALL_KEYS}
    for key, value in but_for_the_mode(before)["control"].items():
        assert left["control"][key] == value
    guard = entry.runtime_data.config.control.loop.control.valve_guard
    assert (guard.small_rooms, guard.small_frost_alone) == ((bath,), tick)
    assert issue(rig) is None


async def test_the_hold_and_the_marks_can_be_answered_in_one_go(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The hold reveals the list, the list the tick: each once the form shows it."""
    _, bath = house(rig, monkeypatch)
    await running(rig)
    tried = await try_mode(rig, **{SWITCH: True, SMALL_ROOMS: [bath], SMALL_FROST: False})
    assert tried.saved
    assert stored(rig)[SWITCH] is True
    assert small_stored(rig) == {SMALL_ROOMS: [bath], SMALL_FROST: False}


async def test_the_tick_switched_on_again_is_stored_as_on(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, bath = house(rig, monkeypatch)
    entry = await running(rig, **{SWITCH: True, SMALL_ROOMS: [bath], SMALL_FROST: False})
    assert (await try_mode(rig, **{SMALL_FROST: True})).saved
    assert small_stored(rig).get(SMALL_FROST, True) is True
    guard = entry.runtime_data.config.control.loop.control.valve_guard
    assert guard.small_frost_alone is True


async def test_while_vt_reloads_a_list_is_not_judged(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same answer is refused while VT holds its rooms, and taken while it holds none: nobody
    can tell then which rooms are left. The room taken off the list is on a plain head now, which
    never tells its opening, so it is none to wait for."""
    asks_decider(monkeypatch, True)
    bath, wc = relay_bath(rig), rig.zones.add("wc", hvac_action="idle")
    await running(rig, **{SWITCH: True, SMALL_ROOMS: [bath, wc]})
    await refused_on_the_list(rig, **{SMALL_ROOMS: [bath]})
    rig.zones.withdraw()
    assert (await try_mode(rig, **{SMALL_ROOMS: [bath]})).saved
    assert small_stored(rig)[SMALL_ROOMS] == [bath]


async def test_a_stored_list_that_no_longer_fits_is_taken_unchanged(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The other rooms left VT: a save of anything else must not be held up by the list. Changed,
    it is judged."""
    asks_decider(monkeypatch, True)
    bath, wc = relay_bath(rig), rig.zones.add("wc", hvac_action="idle")
    entry = await running(rig, **{SWITCH: True, SMALL_ROOMS: [bath, wc]})
    before = copy.deepcopy(dict(entry.options))
    assert (await try_mode(rig)).saved
    assert small_stored(rig) == {SMALL_ROOMS: before["control"][SMALL_ROOMS]}
    assert (await try_mode(rig, **{WAIT: 7})).saved
    assert stored(rig)[WAIT] == 7
    await refused_on_the_list(rig, **{SMALL_ROOMS: [bath]})


# --- unchanged means unchanged --------------------------------------------------------------------


@pytest.mark.parametrize(
    "kept",
    [
        {},
        {SMALL_ROOMS: []},
        {SMALL_ROOMS: ("bath",)},
        {SMALL_ROOMS: ("bath",), SMALL_FROST: True},
        {SMALL_ROOMS: ("bath",), SMALL_FROST: False},
        {SMALL_ROOMS: ("wc", "bath"), SMALL_FROST: False},  # not in the order of the names
        {SMALL_FROST: False},  # a tick with no room left
    ],
    ids=repr,
)
async def test_the_form_saved_unchanged_writes_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, kept: dict[str, Any]
) -> None:
    house(rig, monkeypatch)
    relay_bath(rig, "wc")
    keys = dict(kept)
    if isinstance(keys.get(SMALL_ROOMS), tuple):
        keys[SMALL_ROOMS] = climates(rig, *keys[SMALL_ROOMS])
    numbers = {START: 60, STOP: 30, WAIT: 5, "valve_guard_opening_min": 3}
    entry = await running(rig, **{SWITCH: True}, **numbers, **keys)
    before = copy.deepcopy(dict(entry.options))
    for _ in range(2):
        assert (await try_mode(rig)).saved
        assert but_for_the_mode(entry.options) == but_for_the_mode(before)


async def test_an_emptied_list_is_written_and_no_room_is_marked_any_more(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An empty list is written only where one is stored; the hidden tick stays as it was."""
    _, bath = house(rig, monkeypatch)
    entry = await running(rig, **{SWITCH: True, SMALL_ROOMS: [bath], SMALL_FROST: False})
    assert (await try_mode(rig, **{SMALL_ROOMS: []})).saved
    assert small_stored(rig) == {SMALL_ROOMS: [], SMALL_FROST: False}
    guard = entry.runtime_data.config.control.loop.control.valve_guard
    assert guard.small_rooms == ()


async def test_the_hold_switched_off_keeps_both_and_on_again_shows_them(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, bath = house(rig, monkeypatch)
    keys = {SMALL_ROOMS: [bath], SMALL_FROST: False}
    await running(rig, **{SWITCH: True}, **keys)
    assert (await try_mode(rig, **{SWITCH: False})).saved
    assert stored(rig)[SWITCH] is False
    assert small_stored(rig) == keys
    assert await shown(rig) == {}
    assert (await try_mode(rig, **{SWITCH: True})).saved
    assert small_stored(rig) == keys
    assert await shown(rig) == keys


async def test_monitoring_only_keeps_both_unjudged(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    bath = relay_bath(rig)  # no room to wait for
    entry = await running(rig, **{SWITCH: True, SMALL_ROOMS: [bath], SMALL_FROST: False})
    before = copy.deepcopy(dict(entry.options["control"]))
    assert (await try_mode(rig, control_mode="monitor")).saved
    for key in SMALL_KEYS:
        assert entry.options["control"][key] == before[key]


# --- the notes and the words ----------------------------------------------------------------------


async def test_the_note_on_rooms_that_cannot_reach_the_sum_leaves_marked_ones_out(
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
    assert (await try_mode(rig, **{SMALL_ROOMS: [bath]})).saved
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
    assert (await try_mode(rig, **{SMALL_ROOMS: [bath]})).saved
    assert await notes(rig) == before


@pytest.mark.parametrize(
    ("imperial", "below", "over"), [(False, "7 °C", "9 °C"), (True, "44.6 °F", "48.2 °F")]
)
async def test_the_ticks_words_give_both_temperatures_in_the_users_unit(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, imperial: bool, below: str, over: str
) -> None:
    """The form fills both placeholders of the tick's description, and the guard's notes do not
    hold them."""
    _, bath = house(rig, monkeypatch)
    if imperial:
        rig.hass.config.units = US_CUSTOMARY_SYSTEM
    await running(rig, **{SWITCH: True, SMALL_ROOMS: [bath]})
    form = await open_mode(rig)
    given = form["description_placeholders"]
    assert (given["small_frost"], given["small_release"]) == (below, over)
    for language in ("en", "pl"):
        texts = json.loads((TEXTS / f"{language}.json").read_text(encoding="utf-8"))
        said = texts["options"]["step"]["mode"]["data_description"][SMALL_FROST]
        assert set(re.findall(r"{(\w+)}", said)) == {"small_frost", "small_release"}
    assert below not in guard_text(form)
    abort_open(rig)


# --- the setup -----------------------------------------------------------------------------------


async def test_at_setup_the_two_come_and_are_judged_as_in_the_settings(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same fields, the same refusal, the same answers taken, in the first setup."""
    flow = hass.config_entries.flow
    bath = zones.add("bath", hvac_action="idle")
    zones.give_relays("bath", ["off"])
    form = await setup_mode_form(hass, zones, monkeypatch, asks=True)
    living = zones.entities["living"]
    assert not set(SMALL_KEYS) & set(fields_of(form))
    full = {"control_mode": "full"}
    answer = control_chain.form_values(form) | full | {SWITCH: HOLD_AND_ALARM}
    form = await flow.async_configure(form["flow_id"], answer)
    assert SMALL_ROOMS in fields_of(form)
    assert set(list_of(form).config["include_entities"]) == {living, bath}
    answer = control_chain.form_values(form) | full | {SMALL_ROOMS: [living, bath]}
    form = await flow.async_configure(form["flow_id"], answer)
    if not form.get("errors"):  # the tick is shown first, then the whole answer is judged
        assert SMALL_FROST in fields_of(form)
        form = await flow.async_configure(form["flow_id"], control_chain.form_values(form) | full)
    assert form["errors"] == {SMALL_ROOMS: NEVER}
    answer = control_chain.form_values(form) | full | {SMALL_ROOMS: [bath]}
    form = await flow.async_configure(form["flow_id"], answer)
    if form["step_id"] == "mode":
        form = await flow.async_configure(form["flow_id"], control_chain.form_values(form) | full)
    assert form["step_id"] == "name"  # taken: the setup goes on
    flow.async_abort(form["flow_id"])
