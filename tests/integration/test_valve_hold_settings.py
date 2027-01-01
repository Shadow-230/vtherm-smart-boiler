"""W9 (``docs/en/development/plans/plan-w61-enough-flow.md``, "The settings", R32, R34, R36; the
contract ``research/2026-12-31-plan-w61/contract-w9-3.md``, 1): "Keep the last valves open until the
pump stops" in "Control mode", and the notes under it.

Written from the plan and the contract, not from the code. One tick, off by default, at the
advanced level, last in the form, shown only where it can act: VT 14 or newer, no bypass or
low-loss header, and a room with a valve VT regulates on a circuit whose water goes straight there.
With VT 14 one stored on is always shown, at the simple level too and where it does nothing now,
with a note that says why, so that it can be switched off. Hidden, what is stored stays and does
nothing. While VT holds no room the tick is shown, and refused if newly set. Notes name, without
refusing, what keeps it from acting; what nobody can know yet — the signals before their forms were
answered, the rooms before VT has told any — is not named. Only a stored yes is one: with anything
else the form opens, the tick is off, and control holds no valve.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
import re
from collections.abc import Mapping
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import selector

from custom_components.vtherm_smart_boiler import config_flow as flow
from custom_components.vtherm_smart_boiler.config import EntryConfig
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.vtherm_link import RoomOpenings

from . import control_chain
from .guard_support import (
    ALARM_ONLY,
    HOLD_AND_ALARM,
    abort_open,
    fields_of,
    guard_text,
    open_mode,
    try_mode,
)
from .guard_support import SWITCH as GUARD
from .harness import FakeZones
from .test_control import (  # the rig fixture comes with them
    SIGNALS,
    STRAIGHT_CIRCUIT,
    Rig,
    options,
    relay_options,
    rig,  # noqa: F401
    without_control,
)
from .test_outdoor_cutoff_settings import setup_at_mode
from .valve_hold_support import (
    ASKS,
    BAD,
    BYPASS,
    LEFT_OUT,
    NO_FLAME,
    NO_ROOM,
    NO_ROOMS_YET,
    NOTES,
    REGULATED,
    SELDOM,
    SWITCH,
    bad_id,
    heats,
    held,
    note,
    notes,
    notes_in,
    nothing_told,
    regulated,
    running,
    shown,
    stored,
    texts,
    valve_writes,
    vt,
    vt14,  # noqa: F401
    vt_asks,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations", "vt14")

LANGUAGES = ("en", "pl")
FLOWS = ("config", "options")
MIXED, TARGET = "sensor.mixed", "number.mixer"


async def tick(rig: Rig) -> bool | None:
    """The tick as the form shows it; ``None`` where it is hidden."""
    form = await open_mode(rig)
    value = control_chain.form_values(form).get(SWITCH)
    assert (SWITCH in fields_of(form)) == (value is not None)
    abort_open(rig)
    return value


def but_for_the_mode(entry_options: Mapping[str, Any]) -> dict[str, Any]:
    """The options without the control mode, which the rig's entry, as an older one, does not hold
    and the form writes at its first save."""
    left = copy.deepcopy(dict(entry_options))
    left["boiler"] = {k: v for k, v in left["boiler"].items() if k != "control_mode"}
    return left


async def hidden_and_left_alone(rig: Rig) -> None:
    """No tick, none of its notes, and a save leaves what is stored as it was."""
    before = repr(stored(rig))
    assert await tick(rig) is None
    assert await notes(rig) == set()
    assert (await try_mode(rig)).saved
    assert repr(stored(rig)) == before


# --- shown and hidden: the level ------------------------------------------------------------------


async def test_the_tick_is_shown_off_at_the_advanced_level(rig: Rig) -> None:
    """Everything fits: VT 14, a regulated valve on a straight circuit, no bypass. Off at first."""
    regulated(rig)
    await running(rig)
    assert await tick(rig) is False


async def test_the_tick_is_a_switch_and_the_last_field_of_the_form(rig: Rig) -> None:
    regulated(rig)
    await running(rig, least_pause=True, least_pause_min=5, **{GUARD: True})
    form = await open_mode(rig)
    abort_open(rig)
    names = fields_of(form)
    assert names[-1] == SWITCH
    assert names.index("least_pause_min") < names.index(SWITCH)
    boxes = {str(marker): box for marker, box in form["data_schema"].schema.items()}
    assert isinstance(boxes[SWITCH], selector.BooleanSelector)


@pytest.mark.parametrize("level", ["simple", None])
async def test_the_tick_is_hidden_below_the_advanced_level(rig: Rig, level: str | None) -> None:
    """``None``: an entry that holds no level."""
    regulated(rig)
    await running(rig, level)
    await hidden_and_left_alone(rig)


async def test_one_stored_on_is_shown_at_the_simple_level_and_can_be_switched_off(rig: Rig) -> None:
    regulated(rig)
    await running(rig, "simple", **{SWITCH: True})
    assert await tick(rig) is True
    assert (await try_mode(rig, **{SWITCH: False})).saved
    assert stored(rig) == {SWITCH: False}
    assert await tick(rig) is None  # off, and the simple level: hidden again


@pytest.mark.parametrize("value", [False, *BAD], ids=bad_id)
async def test_at_the_simple_level_only_a_stored_yes_shows_it(rig: Rig, value: Any) -> None:
    """Negative: a stored value that is no yes counts as off, so nothing is there to switch off;
    hidden, it is left as it is."""
    regulated(rig)
    entry = await running(rig, "simple", **{SWITCH: value})
    assert entry.state is ConfigEntryState.LOADED
    await hidden_and_left_alone(rig)


async def test_monitoring_only_hides_it_and_keeps_what_is_stored(rig: Rig) -> None:
    regulated(rig)
    await running(rig, **{SWITCH: True})
    assert (await try_mode(rig, control_mode="monitor")).saved
    assert stored(rig) == {SWITCH: True}
    assert await tick(rig) is None


async def test_without_a_control_section_there_is_no_tick(rig: Rig) -> None:
    regulated(rig)
    await running(rig, base=without_control(options(rig.zones)) | {"control": {}})
    assert await tick(rig) is None


# --- shown and hidden: VT's version, the bypass, the rooms, each alone ----------------------------


@pytest.mark.parametrize("version", ["14.0.0", "14.0.0-beta1", "14.0.0.beta1", "14.1.0", "15.0.0"])
async def test_from_vt_14_on_it_is_shown_a_pre_release_too(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, version: str
) -> None:
    vt(monkeypatch, version)
    regulated(rig)
    await running(rig)
    assert await tick(rig) is False


@pytest.mark.parametrize(
    "version", ["13.0.2", "13.1.1", "12.1.1", "10.4.0", "0.0.0", "", "abc", "v", "nan", None]
)
@pytest.mark.parametrize("value", [None, True])
async def test_with_an_older_vt_or_one_not_known_it_is_hidden_though_stored_on(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, version: str | None, value: bool | None
) -> None:
    """Unlike the least pause: an older VT put back holds nothing, so there is nothing to switch
    off. The stored value is left as it is."""
    vt(monkeypatch, version)
    regulated(rig)
    await running(rig, **{} if value is None else {SWITCH: value})
    await hidden_and_left_alone(rig)


# Nothing stored, a clear no, and what is no yes.
NOT_ON: list[dict[str, Any]] = [{}, {SWITCH: False}, {SWITCH: "yes"}, {SWITCH: 1}]


@pytest.mark.parametrize("given", NOT_ON, ids=repr)
async def test_with_a_bypass_or_a_low_loss_header_it_is_hidden_unless_stored_on(
    rig: Rig, given: dict[str, Any]
) -> None:
    regulated(rig)
    await running(rig, boiler={"bypass": True}, **given)
    await hidden_and_left_alone(rig)


async def test_with_the_bypass_answered_no_it_is_shown(rig: Rig) -> None:
    regulated(rig)
    await running(rig, boiler={"bypass": False})
    assert await tick(rig) is False


def unfit(rig: Rig, kind: str) -> None:
    """The one room with a device of a kind that is never held."""
    if kind == "over_valve":
        rig.zones.give_valves("living", 60, kind="over_valve")
    elif kind == "relay":
        rig.zones.give_relays("living", ["on"])


@pytest.mark.parametrize("given", NOT_ON, ids=repr)
@pytest.mark.parametrize("kind", ["over_valve", "relay", "plain head"])
async def test_with_no_room_whose_valve_vt_regulates_it_is_hidden_unless_stored_on(
    rig: Rig, kind: str, given: dict[str, Any]
) -> None:
    """An ``over_valve``, a relay, a head that tells no opening: none of them can be held."""
    unfit(rig, kind)
    await running(rig, **given)
    await hidden_and_left_alone(rig)


async def test_one_fitting_room_beside_others_is_enough(rig: Rig) -> None:
    rig.zones.give_relays("living", ["on"])
    rig.zones.add("bath", hvac_action="idle")
    regulated(rig, "bath")
    await running(rig)
    assert await tick(rig) is False


# --- shown and hidden: the circuits --------------------------------------------------------------


def circuit(kind: str) -> dict[str, Any]:
    """The one circuit of the house, of a kind."""
    kinds: dict[str, dict[str, Any]] = {
        "straight": STRAIGHT_CIRCUIT,
        "fixed valve": {"id": "main", "control": "passive_fixed", "fixed_temperature": 40},
        "mixing valve": {
            "id": "main",
            "control": "mixing_valve",
            "max_flow": 40.0,
            "flow_entity": MIXED,
            "mixing_target": "fixed",
            "mixing_temperature": 30.0,
            "mixing_drive": "target",
            "mixing_target_entity": TARGET,
        },
        "other automation": {
            "id": "main",
            "control": "separate",
            "request_entity": "input_boolean.asks",
        },
    }
    return kinds[kind]


@pytest.mark.parametrize("kind", ["straight", "fixed valve"])
async def test_a_room_straight_from_the_boiler_or_behind_a_fixed_valve_shows_it(
    rig: Rig, kind: str
) -> None:
    regulated(rig)
    entry = await running(rig, circuits=[circuit(kind)], **{GUARD: True})
    assert entry.state is ConfigEntryState.LOADED
    assert await tick(rig) is False
    assert await notes(rig) == set()


@pytest.mark.parametrize("given", NOT_ON, ids=repr)
@pytest.mark.parametrize("kind", ["mixing valve", "other automation"])
async def test_rooms_only_behind_a_mixing_valve_or_on_other_automation_hide_it_unless_stored_on(
    rig: Rig, kind: str, given: dict[str, Any]
) -> None:
    """R32: there no valve is held, though VT regulates it."""
    regulated(rig)
    rig.hass.states.async_set(MIXED, "29.0", {"unit_of_measurement": "°C"})
    entry = await running(rig, circuits=[circuit(kind)], **given)
    assert entry.state is ConfigEntryState.LOADED
    await hidden_and_left_alone(rig)


async def test_a_room_on_a_straight_circuit_beside_a_mixed_one_is_enough(rig: Rig) -> None:
    regulated(rig)
    bath = rig.zones.add("bath", hvac_action="idle")
    regulated(rig, "bath")
    rig.hass.states.async_set(MIXED, "29.0", {"unit_of_measurement": "°C"})
    straight = {**STRAIGHT_CIRCUIT, "zones": [rig.zones.entities["living"]]}
    mixed = circuit("mixing valve") | {"id": "floor", "zones": [bath]}
    await running(rig, circuits=[straight, mixed])
    shows, text = await shown(rig)
    assert shows
    assert note(LEFT_OUT, rooms="fake bath") in text  # and the mixed one is named as left out


async def test_a_room_outside_the_boiler_on_purpose_is_no_reason_to_show_it(rig: Rig) -> None:
    """The only valve VT regulates is in a room left outside the boiler on purpose."""
    bypass = rig.zones.add("bypass", hvac_action="idle")
    regulated(rig, "bypass")
    rig.zones.configure("bypass", used_by_controls_central_boiler=False)
    await running(rig, circuits=[STRAIGHT_CIRCUIT | {"outside_boiler": [bypass]}])
    await hidden_and_left_alone(rig)


def house_by_hand(circuits: Any, **boiler: Any) -> dict[str, Any]:
    return {
        "level": "advanced",
        "boiler": {"connection": "opentherm_gw", "class": "flow_setpoint", "control_mode": "full"}
        | boiler,
        "control": {"write_path": "opentherm_gw", "topology": "gateway_standalone"},
        "circuits": circuits,
    }


def view_of(*rooms: RoomOpenings, **more: Any) -> flow.GuardView:
    """What the form reads of a VT 14 with these rooms."""
    return flow.GuardView(offered=True, holds_valves=True, rooms=rooms, **more)


FITS = RoomOpenings("climate.a", True, regulated=True)


@pytest.mark.parametrize("bad", [[{"id": "main", "control": "no_such_kind"}], "main", 5], ids=repr)
def test_circuits_that_cannot_be_read_leave_it_to_vts_word(bad: Any) -> None:
    """Negative (wrong type, unknown kind): nobody can tell the circuits, so a valve VT regulates
    is enough to show the tick, and a house with none still hides it. Never an error."""
    found = house_by_hand(bad)
    assert flow.hold_shown(found, {}, view_of(FITS)) is True
    assert flow.hold_shown(found, {}, view_of(RoomOpenings("climate.a", True))) is False


def test_an_unknown_kind_of_circuit_is_one_that_cannot_be_read() -> None:
    """What the test above stands on."""
    found = house_by_hand([{"id": "main", "control": "no_such_kind"}])
    with pytest.raises((ValueError, KeyError, TypeError)):
        EntryConfig.from_options(found, strict_control=False)


@pytest.mark.parametrize("odd", ["yes", 1, None, [], "false"], ids=repr)
def test_a_bypass_stored_as_no_yes_or_no_hides_nothing(odd: Any) -> None:
    """Negative: only a clear yes is a bypass, as the limit's own note reads it."""
    found = house_by_hand([STRAIGHT_CIRCUIT], bypass=odd)
    assert flow.hold_shown(found, {}, view_of(FITS)) is True


# --- stored on, and doing nothing now ------------------------------------------------------------

UNFIT = ("over_valve", "relay", "plain head", "mixing valve", "other automation", "outside")
IDLE = ("bypass", *UNFIT)


async def idle(
    rig: Rig, why: str, level: str = "advanced", *, without: tuple[str, ...] = (), **control: Any
) -> set[str]:
    """A house with the tick stored on, where nothing can be held because of ``why``; the notes of
    the tick that must stand there. Without a fitting room, the rooms' own note names them too."""
    given: dict[str, Any] = {"without": without, SWITCH: True} | control
    if why == "bypass":
        regulated(rig)
        await running(rig, level, boiler={"bypass": True}, **given)
        return {BYPASS}
    if why in ("mixing valve", "other automation"):
        regulated(rig)
        rig.hass.states.async_set(MIXED, "29.0", {"unit_of_measurement": "°C"})
        await running(rig, level, circuits=[circuit(why)], **given)
    elif why == "outside":  # the only valve that could be held, in a room outside the boiler
        aside = rig.zones.add("aside", hvac_action="idle")
        regulated(rig, "aside")
        rig.zones.configure("aside", used_by_controls_central_boiler=False)
        circuits = [STRAIGHT_CIRCUIT | {"outside_boiler": [aside]}]
        await running(rig, level, circuits=circuits, **given)
    else:
        unfit(rig, why)
        await running(rig, level, **given)
    return {NO_ROOM, LEFT_OUT}


@pytest.mark.parametrize("level", ["advanced", "simple"])
@pytest.mark.parametrize("why", IDLE)
async def test_stored_on_it_is_shown_where_it_does_nothing_and_a_note_says_why(
    rig: Rig, why: str, level: str
) -> None:
    """Hidden, nobody could switch it off, nor learn that it does nothing."""
    expected = await idle(rig, why, level)
    assert await tick(rig) is True
    _shows, text = await shown(rig)
    assert notes_in(text) == expected
    assert note(BYPASS if why == "bypass" else NO_ROOM) in text


@pytest.mark.parametrize("guard", [False, True])
@pytest.mark.parametrize("why", ["bypass", "relay"])
async def test_what_does_nothing_is_never_told_to_act_seldom(
    rig: Rig, why: str, guard: bool
) -> None:
    """Contradictory otherwise: "does nothing" stands in place of "seldom acts", whatever the limit
    does."""
    expected = await idle(rig, why, **{GUARD: guard})
    assert await notes(rig) == expected
    assert SELDOM not in expected


async def test_with_a_bypass_its_note_stands_alone(rig: Rig) -> None:
    """Everything else in its way too — no flame signal, the limit at "alarm only", a room that is
    left out: the one thing to know is that it does nothing."""
    rig.zones.add("bath", hvac_action="idle")
    rig.zones.give_relays("bath", ["on"])
    assert await idle(rig, "bypass", without=(Signal.FLAME.value,)) == {BYPASS}
    assert await notes(rig) == {BYPASS}


async def test_with_no_fitting_room_and_no_flame_both_are_said(rig: Rig) -> None:
    await idle(rig, "relay", without=(Signal.FLAME.value,))
    assert await notes(rig) == {NO_FLAME, NO_ROOM, LEFT_OUT}


@pytest.mark.parametrize("why", ["bypass", "relay"])
async def test_why_it_does_nothing_is_said_in_home_assistants_language(rig: Rig, why: str) -> None:
    rig.hass.config.language = "pl"
    await idle(rig, why)
    _shows, text = await shown(rig)
    assert note(BYPASS if why == "bypass" else NO_ROOM, "pl") in text


@pytest.mark.parametrize("level", ["advanced", "simple"])
@pytest.mark.parametrize("why", IDLE)
async def test_unticked_where_it_does_nothing_it_is_stored_off_and_gone(
    rig: Rig, why: str, level: str
) -> None:
    await idle(rig, why, level)
    assert (await try_mode(rig, **{SWITCH: False})).saved
    assert stored(rig) == {SWITCH: False}
    await hidden_and_left_alone(rig)


@pytest.mark.parametrize("why", IDLE)
async def test_where_it_does_nothing_a_save_of_another_field_loses_nothing(
    rig: Rig, why: str
) -> None:
    await idle(rig, why)
    assert rig.entry is not None
    before = copy.deepcopy(dict(rig.entry.options))
    assert (await try_mode(rig)).saved  # confirmed as it is
    assert but_for_the_mode(rig.entry.options) == but_for_the_mode(before)
    assert (await try_mode(rig, least_pause=True, least_pause_min=7)).saved
    control = rig.entry.options["control"]
    assert (control["least_pause"], control["least_pause_min"]) == (True, 7)
    assert control[SWITCH] is True
    left = {k: v for k, v in control.items() if k not in ("least_pause", "least_pause_min")}
    assert left == before["control"]
    assert await tick(rig) is True


@pytest.mark.parametrize("version", ["13.0.2", "", "abc", None])
@pytest.mark.parametrize("why", ["bypass", "relay"])
async def test_where_it_does_nothing_an_older_vt_hides_it_all_the_same(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, why: str, version: str | None
) -> None:
    """VT 13, or a version not known: hidden with its notes, and a save keeps the stored yes."""
    vt(monkeypatch, version)
    await idle(rig, why)
    await hidden_and_left_alone(rig)
    assert stored(rig) == {SWITCH: True}


@pytest.mark.parametrize("why", ["bypass", "relay"])
async def test_while_vt_reloads_one_stored_on_is_neither_refused_nor_lost(
    rig: Rig, why: str
) -> None:
    """Negative (missing): with no room held now nobody can say that none fits; the bypass is the
    boiler's, and known all the same."""
    await idle(rig, why)
    rig.zones.withdraw()
    assert await tick(rig) is True
    found = await notes(rig)
    assert NO_ROOM not in found
    assert (found == {BYPASS}) is (why == "bypass")
    assert (await try_mode(rig)).saved
    assert stored(rig) == {SWITCH: True}


@pytest.mark.parametrize("odd", ["yes", 1, None, [], "false"], ids=repr)
def test_a_bypass_stored_as_no_yes_or_no_is_not_told_as_one(odd: Any) -> None:
    """Negative: as above, only a clear yes is a bypass."""
    found = house_by_hand([STRAIGHT_CIRCUIT], bypass=odd)
    found["control"][SWITCH] = True
    assert BYPASS not in {key for key, _words in flow.hold_notes(found, {}, view_of(FITS))}


def test_with_circuits_that_cannot_be_read_only_vts_word_says_that_none_fits() -> None:
    """Negative (wrong type): a valve VT regulates may be held for all anybody knows."""
    found = house_by_hand("main")
    found["control"][SWITCH] = True
    relay = RoomOpenings("climate.a", True)
    for view, expected in ((view_of(FITS), False), (view_of(relay), True)):
        assert flow.hold_shown(found, {}, view) is True
        told = {key for key, _words in flow.hold_notes(found, {}, view)}
        assert (NO_ROOM in told) is expected


# --- saving --------------------------------------------------------------------------------------


async def test_switched_on_it_is_stored_and_comes_back_on(rig: Rig) -> None:
    regulated(rig)
    await running(rig)
    assert (await try_mode(rig, **{SWITCH: True})).saved
    assert stored(rig) == {SWITCH: True}
    assert await tick(rig) is True


async def test_switched_off_it_is_stored_off(rig: Rig) -> None:
    regulated(rig)
    await running(rig, **{SWITCH: True})
    assert (await try_mode(rig, **{SWITCH: False})).saved
    assert stored(rig) == {SWITCH: False}
    assert await tick(rig) is False


@pytest.mark.parametrize("value", [None, True, False])
async def test_the_form_saved_unchanged_changes_nothing(rig: Rig, value: bool | None) -> None:
    """Off where nothing is stored is not written either."""
    regulated(rig)
    entry = await running(rig, **{} if value is None else {SWITCH: value})
    before = copy.deepcopy(dict(entry.options))
    assert (await try_mode(rig)).saved
    assert but_for_the_mode(entry.options) == but_for_the_mode(before)


async def test_it_touches_neither_the_limit_nor_the_pause(rig: Rig) -> None:
    regulated(rig)
    entry = await running(rig, least_pause=True, least_pause_min=6, **{GUARD: True})
    before = copy.deepcopy(dict(entry.options["control"]))
    assert (await try_mode(rig, **{SWITCH: True})).saved
    after = dict(entry.options["control"])
    assert after[SWITCH] is True
    for key in (GUARD, "least_pause", "least_pause_min"):
        assert after[key] == before[key], key


@pytest.mark.parametrize("bad", ["maybe", 2, None, [True], {"on": True}], ids=bad_id)
async def test_an_answer_that_is_no_yes_or_no_is_stored_as_a_clear_one(rig: Rig, bad: Any) -> None:
    """Negative (wrong type, missing): Home Assistant's switch reads any answer as a yes or a no
    before the form has it; what is stored is that, never what was sent."""
    regulated(rig)
    await running(rig)
    assert (await try_mode(rig, **{SWITCH: bad})).saved
    assert stored(rig) == ({} if bad is None else {SWITCH: True})
    assert stored(rig).get(SWITCH, True) is True


# --- a stored value that is no yes or no ----------------------------------------------------------


@pytest.mark.parametrize("bad", BAD, ids=bad_id)
async def test_a_wrong_stored_value_is_shown_off_and_mended_by_a_save(rig: Rig, bad: Any) -> None:
    """Negative (wrong type, a number for a flag, NaN, a list, nothing): the entry loads, the form
    opens with the tick off, and a save writes a clear "off" in its place, never an "on"; an empty
    one already reads as off and stays."""
    regulated(rig)
    entry = await running(rig, **{SWITCH: bad})
    assert entry.state is ConfigEntryState.LOADED
    assert await tick(rig) is False
    assert (await try_mode(rig)).saved
    assert stored(rig)[SWITCH] is (None if bad is None else False)
    assert entry.state is ConfigEntryState.LOADED


@pytest.mark.parametrize("bad", ["yes", 1, float("nan"), [True]], ids=bad_id)
async def test_a_wrong_stored_value_can_be_switched_on(rig: Rig, bad: Any) -> None:
    regulated(rig)
    await running(rig, **{SWITCH: bad})
    assert (await try_mode(rig, **{SWITCH: True})).saved
    assert stored(rig)[SWITCH] is True


# --- the same at control's level ------------------------------------------------------------------


async def test_with_the_tick_on_control_holds_the_last_valve(rig: Rig) -> None:
    """What the negative tests below are measured against: the same house, the option on. VT asks
    to close the last valve, and the plugin keeps it open."""
    await held(rig)
    assert rig.state("binary_sensor", "valve_held").state == "on"
    assert valve_writes(rig) == []  # held where it stands: nothing is written yet


@pytest.mark.parametrize("value", [False, *BAD], ids=bad_id)
async def test_with_it_off_or_wrong_control_holds_nothing_and_heats_on(
    rig: Rig, value: Any
) -> None:
    """Negative, at control's level: VT closes its valve itself, the plugin writes no valve, keeps
    no note, and goes on controlling the boiler."""
    await heats(rig, **{SWITCH: value})
    calls = len(rig.gateway.calls)
    assert await vt_asks(rig, 0) is None
    await rig.advance(300)
    assert valve_writes(rig) == []
    assert rig.entry is not None
    assert rig.entry.runtime_data.valve_writer.held_valves == frozenset()
    assert rig.entry.runtime_data.control.enabled is True
    assert len(rig.gateway.calls) > calls  # the boiler is still told what to do
    assert ("ch", False) not in rig.gateway.calls


async def test_with_a_bypass_a_stored_yes_holds_nothing(rig: Rig) -> None:
    """A hidden "on" does nothing."""
    await heats(rig, boiler={"bypass": True}, **{SWITCH: True})
    assert await vt_asks(rig, 0) is None
    await rig.advance(60)
    assert valve_writes(rig) == []


async def test_without_the_flames_signal_a_stored_yes_holds_nothing(rig: Rig) -> None:
    """What the note says is true: on a gateway control does not even switch on without it, and
    VT's closing is left to VT."""
    regulated(rig)
    rig.zones.set("living", **ASKS)
    await running(rig, without=(Signal.FLAME.value,), **{SWITCH: True})
    with pytest.raises(ServiceValidationError):
        await rig.switch(True)
    await rig.advance(120)
    assert await vt_asks(rig, 60) is None
    assert await vt_asks(rig, 0) is None
    await rig.advance(60)
    assert valve_writes(rig) == []
    assert ("ch", True) not in rig.gateway.calls


@pytest.mark.parametrize("version", ["13.1.1", "", "abc", None])
async def test_with_an_older_vt_a_stored_yes_holds_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, version: str | None
) -> None:
    vt(monkeypatch, version)
    await heats(rig, **{SWITCH: True})
    assert await vt_asks(rig, 0) is None
    await rig.advance(60)
    assert valve_writes(rig) == []


# --- no room told yet -----------------------------------------------------------------------------


async def test_with_no_room_told_yet_it_is_shown_and_refused_when_newly_set(rig: Rig) -> None:
    """Nobody can say yet whether any valve may be held: shown, refused on its own field with words
    of its own, and nothing is written."""
    regulated(rig)
    nothing_told(rig.hass, rig.zones)
    entry = await running(rig)
    before = copy.deepcopy(dict(entry.options))
    assert await tick(rig) is False
    tried = await try_mode(rig, **{SWITCH: True})
    assert not tried.saved
    assert tried.result["errors"] == {SWITCH: NO_ROOMS_YET}
    assert dict(entry.options) == before


async def test_with_no_room_told_yet_the_form_is_saved_with_the_tick_off(rig: Rig) -> None:
    regulated(rig)
    nothing_told(rig.hass, rig.zones)
    await running(rig)
    assert (await try_mode(rig)).saved
    assert stored(rig) == {}


@pytest.mark.parametrize("bad", ["yes", 1, float("nan")], ids=bad_id)
async def test_with_no_room_told_yet_a_wrong_stored_value_is_no_stored_yes(
    rig: Rig, bad: Any
) -> None:
    """Negative: it counts as off, so switching it on is new, and refused."""
    regulated(rig)
    nothing_told(rig.hass, rig.zones)
    await running(rig, **{SWITCH: bad})
    tried = await try_mode(rig, **{SWITCH: True})
    assert tried.result["errors"] == {SWITCH: NO_ROOMS_YET}
    assert repr(stored(rig)) == repr({SWITCH: bad})


@pytest.mark.parametrize("answer", [True, False])
async def test_one_stored_on_is_never_refused_for_want_of_rooms(rig: Rig, answer: bool) -> None:
    regulated(rig)
    nothing_told(rig.hass, rig.zones)
    await running(rig, **{SWITCH: True})
    assert await tick(rig) is True
    assert (await try_mode(rig, **{SWITCH: answer})).saved
    assert stored(rig) == {SWITCH: answer}


async def test_once_a_room_is_told_it_is_taken(rig: Rig) -> None:
    regulated(rig)
    nothing_told(rig.hass, rig.zones)
    await running(rig)
    assert (await try_mode(rig, **{SWITCH: True})).result["errors"] == {SWITCH: NO_ROOMS_YET}
    rig.zones.hand_over()
    assert (await try_mode(rig, **{SWITCH: True})).saved
    assert stored(rig) == {SWITCH: True}


async def test_while_vt_reloads_a_new_tick_is_refused_as_the_limit_is(rig: Rig) -> None:
    """VT holds no thermostat now, though it told its rooms' valves earlier in this run: refused
    for the moment, as the limit of open valves is, and nothing is stored."""
    regulated(rig)
    await running(rig)
    rig.zones.withdraw()
    assert await tick(rig) is False
    assert not (await try_mode(rig, **{SWITCH: True})).saved
    assert stored(rig) == {}


@pytest.mark.parametrize("value", [None, True])
async def test_while_vt_reloads_a_room_outside_the_boiler_does_not_hide_it(
    rig: Rig, value: bool | None
) -> None:
    """A house with a fitting room and one left outside the boiler on purpose, VT holding neither
    for a moment: that the second told its valve earlier says nothing of the first."""
    regulated(rig)
    bypass = rig.zones.add("bypass", hvac_action="idle")
    rig.zones.give_relays("bypass", ["off"])
    rig.zones.configure("bypass", used_by_controls_central_boiler=False)
    circuits = [STRAIGHT_CIRCUIT | {"outside_boiler": [bypass]}]
    await running(rig, circuits=circuits, **({} if value is None else {SWITCH: value}))
    assert await tick(rig) is bool(value)
    rig.zones.withdraw()
    assert await tick(rig) is bool(value)


def test_the_tick_is_taken_only_while_vt_holds_its_rooms() -> None:
    """The rule by itself."""
    found = house_by_hand([STRAIGHT_CIRCUIT])
    answers = {SWITCH: True}
    assert flow.hold_errors(found, answers, view_of(FITS)) == {}
    for view in (view_of(FITS, handed_over=False), view_of(handed_over=False)):
        assert flow.hold_errors(found, answers, view) == {SWITCH: NO_ROOMS_YET}


def test_the_refusal_has_a_text_of_its_own_in_each_flow_and_language() -> None:
    for language in LANGUAGES:
        for where in FLOWS:
            errors = texts(language)[where]["error"]
            text = errors[NO_ROOMS_YET]
            assert text.strip(), (language, where)
            assert not re.findall(r"{\w+}", text)  # the form fills none for it
            assert text != errors["valve_guard_no_rooms_yet"]  # the limit's is another choice
            assert "Versatile Thermostat" in text


async def test_at_setup_it_is_not_asked_and_the_setup_goes_on(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """The level of detail is asked after this step, so the advanced tick is not there yet."""
    zones.add("living", hvac_action="idle")
    zones.give_valves("living", 40, kind=REGULATED)
    manager = hass.config_entries.flow
    result = await setup_at_mode(hass)
    result = await manager.async_configure(result["flow_id"], {"control_mode": "full"})
    assert result["step_id"] == "mode"
    assert SWITCH not in fields_of(result)
    values = control_chain.form_values(result) | {"control_mode": "full"}
    result = await manager.async_configure(result["flow_id"], values)
    assert result["step_id"] == "name"
    manager.async_abort(result["flow_id"])


# --- the notes, each alone ------------------------------------------------------------------------


@pytest.mark.parametrize("value", [None, True])
async def test_with_all_in_order_no_note_stands(rig: Rig, value: bool | None) -> None:
    """The flame is mapped, the limit holds heating, every room's valve may be held."""
    regulated(rig)
    await running(rig, **{GUARD: True}, **({} if value is None else {SWITCH: value}))
    assert await tick(rig) is bool(value)
    assert await notes(rig) == set()


@pytest.mark.parametrize("value", [None, True])
async def test_without_the_flames_signal_the_form_says_so(rig: Rig, value: bool | None) -> None:
    """On and off alike: setting the tick does not show the form again."""
    regulated(rig)
    given = {} if value is None else {SWITCH: value}
    await running(rig, without=(Signal.FLAME.value,), **{GUARD: True}, **given)
    _shows, text = await shown(rig)
    assert notes_in(text) == {NO_FLAME}
    assert note(NO_FLAME) in text


@pytest.mark.parametrize(
    "signals", [{"flame": ""}, {"flame": None}, {}, "flame", None, ["flame"]], ids=repr
)
def test_a_flame_stored_empty_or_signals_of_another_shape_are_no_flame(signals: Any) -> None:
    """Negative (empty, missing, wrong type)."""
    found = house_by_hand([STRAIGHT_CIRCUIT]) | {"signals": signals}
    assert (NO_FLAME, {}) in flow.hold_notes(found, {}, view_of(FITS))


async def test_on_the_relay_path_no_flame_is_needed(rig: Rig) -> None:
    """The plugin switches the boiler's relay itself, so it knows that the boiler heated."""
    regulated(rig)
    signals = tuple(signal for signal in SIGNALS if signal is not Signal.FLAME)
    await running(rig, base=relay_options(rig.zones, signals), **{GUARD: True})
    assert await tick(rig) is False
    assert await notes(rig) == set()


@pytest.mark.parametrize("value", [None, False, "yes", 1, float("nan")], ids=bad_id)
async def test_with_the_limit_at_alarm_only_the_form_says_it_seldom_acts(
    rig: Rig, value: Any
) -> None:
    """Negative with it: a stored value of the limit that is no yes holds no heating either."""
    regulated(rig)
    await running(rig, **{} if value is None else {GUARD: value})
    _shows, text = await shown(rig)
    assert notes_in(text) == {SELDOM}
    assert note(SELDOM) in text


@pytest.mark.parametrize(
    ("before", "answer", "expected"),
    [(True, ALARM_ONLY, {SELDOM}), (False, HOLD_AND_ALARM, set())],
)
async def test_the_note_follows_the_limit_as_answered(
    rig: Rig, before: bool, answer: str, expected: set[str]
) -> None:
    """The form is shown again — for the pause's length, and the limit's numbers —: the note is that
    of the answer, not of what is stored."""
    regulated(rig)
    await running(rig, **{GUARD: before})
    form = await open_mode(rig)
    sent = control_chain.form_values(form) | {GUARD: answer, "least_pause": True}
    form = await rig.hass.config_entries.options.async_configure(form["flow_id"], sent)
    abort_open(rig)
    assert form["step_id"] == "mode"
    assert "least_pause_min" in fields_of(form)
    assert notes_in(guard_text(form)) == expected


@pytest.mark.parametrize("kind", ["relay", "over_valve", "plain head"])
async def test_a_room_whose_valve_is_never_held_is_named(rig: Rig, kind: str) -> None:
    regulated(rig)
    rig.zones.add("bath", hvac_action="idle")
    if kind == "relay":
        rig.zones.give_relays("bath", ["on"])
    elif kind == "over_valve":
        rig.zones.give_valves("bath", 20, kind="over_valve")
    await running(rig, **{GUARD: True})
    _shows, text = await shown(rig)
    assert notes_in(text) == {LEFT_OUT}
    assert note(LEFT_OUT, rooms="fake bath") in text  # and not the room that may be held


async def test_every_room_left_out_is_named_once(rig: Rig) -> None:
    regulated(rig)
    for room in ("bath", "hall"):
        rig.zones.add(room, hvac_action="idle")
        rig.zones.give_relays(room, ["off"])
    await running(rig, **{GUARD: True})
    _shows, text = await shown(rig)
    assert note(LEFT_OUT, rooms="fake bath, fake hall") in text


async def test_a_room_outside_the_boiler_on_purpose_is_not_named(rig: Rig) -> None:
    """It is none of the rooms the plugin heats, whatever its valve."""
    regulated(rig)
    bypass = rig.zones.add("bypass", hvac_action="idle")
    rig.zones.give_relays("bypass", ["off"])
    rig.zones.configure("bypass", used_by_controls_central_boiler=False)
    circuits = [STRAIGHT_CIRCUIT | {"outside_boiler": [bypass]}]
    await running(rig, circuits=circuits, **{GUARD: True})
    assert await tick(rig) is False
    assert await notes(rig) == set()


async def test_no_room_is_named_before_vt_has_told_any(rig: Rig) -> None:
    regulated(rig)
    rig.zones.add("bath", hvac_action="idle")
    nothing_told(rig.hass, rig.zones)
    await running(rig, **{GUARD: True})
    assert await tick(rig) is False
    assert await notes(rig) == set()


def test_while_vt_reloads_only_the_rooms_it_told_of_are_named() -> None:
    """Of three rooms VT holds no more for now, one told a valve VT regulates, one another device,
    one nothing: of the last nobody can say yet that its valve is never held."""
    names = {"climate.a": "A room", "climate.b": "B room", "climate.c": "C room"}
    rooms = (FITS, RoomOpenings("climate.b", True), RoomOpenings("climate.c", False))
    found = house_by_hand([STRAIGHT_CIRCUIT]) | {"signals": {"flame": "binary_sensor.x"}}
    found["control"][GUARD] = True
    view = view_of(*rooms, handed_over=False, names=names)
    assert flow.hold_notes(found, {}, view) == [(LEFT_OUT, {"rooms": "B room"})]


async def test_the_notes_of_a_tick_that_can_act_stand_together(rig: Rig) -> None:
    regulated(rig)
    rig.zones.add("bath", hvac_action="idle")
    rig.zones.give_relays("bath", ["on"])
    await running(rig, without=(Signal.FLAME.value,))
    assert await notes(rig) == {NO_FLAME, SELDOM, LEFT_OUT}


async def test_the_notes_stand_in_home_assistants_language(rig: Rig) -> None:
    rig.hass.config.language = "pl"
    regulated(rig)
    rig.zones.add("bath", hvac_action="idle")
    rig.zones.give_relays("bath", ["on"])
    await running(rig, without=(Signal.FLAME.value,))
    _shows, text = await shown(rig)
    assert note(NO_FLAME, "pl") in text
    assert note(SELDOM, "pl") in text
    assert note(LEFT_OUT, "pl", rooms="fake bath") in text


# --- what nobody can know yet: the signals of a first setup, the rooms VT does not hold -----------

NO_ALARM, HOT_WATER = "guard_note_no_alarm", "guard_note_alarm_hot_water"
SILENT, NEVER = "guard_note_alarm_rooms", "guard_note_never_tells"
PLAIN = RoomOpenings("climate.plain", False)  # a head that never tells its opening


def named(
    found: Mapping[str, Any], view: flow.GuardView, limit: str = ALARM_ONLY
) -> dict[str, dict[str, str]]:
    """Every note of the limit, the alarm and the tick, by key."""
    answers = {GUARD: limit == HOLD_AND_ALARM}
    return dict([*flow.guard_notes(found, answers, view), *flow.hold_notes(found, answers, view)])


@pytest.mark.parametrize("limit", [ALARM_ONLY, HOLD_AND_ALARM])
def test_before_the_signals_were_asked_none_is_told_as_missing(limit: str) -> None:
    """A first setup asks "Control mode" before "Heating" and "Hot water": what was not asked yet is
    not missing."""
    found = house_by_hand([STRAIGHT_CIRCUIT], dhw="combi")
    assert "signals" not in found
    assert not {NO_ALARM, HOT_WATER, NO_FLAME} & set(named(found, view_of(FITS), limit))


@pytest.mark.parametrize("limit", [ALARM_ONLY, HOLD_AND_ALARM])
@pytest.mark.parametrize("signals", [{}, None, "pump_running", ["flame"], {"flame": ""}], ids=repr)
def test_once_they_were_asked_each_missing_one_is_told(signals: Any, limit: str) -> None:
    """Negative with it (empty, wrong type): a section that holds none of them."""
    found = house_by_hand([STRAIGHT_CIRCUIT], dhw="combi") | {"signals": signals}
    assert {NO_ALARM, HOT_WATER, NO_FLAME} <= set(named(found, view_of(FITS), limit))


def test_a_form_of_the_boilers_left_empty_counts_as_asked() -> None:
    """ "Heating" saved with no signal picked: from then on the notes say what is missing."""
    found = house_by_hand([STRAIGHT_CIRCUIT], dhw="combi")
    flow.apply_panel(found, "heating", {})
    assert {NO_ALARM, HOT_WATER, NO_FLAME} <= set(named(found, view_of(FITS)))


@pytest.mark.parametrize(
    ("signal", "gone"),
    [
        ("pump_running", NO_ALARM),
        ("ch_active", NO_ALARM),
        ("dhw_active", HOT_WATER),
        ("flame", NO_FLAME),
    ],
)
def test_each_signal_takes_away_its_own_note_only(signal: str, gone: str) -> None:
    found = house_by_hand([STRAIGHT_CIRCUIT], dhw="combi")
    found["signals"] = {signal: "binary_sensor.x"}
    expected = {NO_ALARM, HOT_WATER, NO_FLAME} - {gone}
    assert {NO_ALARM, HOT_WATER, NO_FLAME} & set(named(found, view_of(FITS))) == expected


async def test_in_the_real_first_setup_no_note_names_a_signal(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    zones.add("living", hvac_action="idle")
    nothing_told(hass, zones)
    manager = hass.config_entries.flow
    result = await setup_at_mode(hass)
    result = await manager.async_configure(result["flow_id"], {"control_mode": "full"})
    assert result["step_id"] == "mode"
    assert GUARD in fields_of(result)
    text = guard_text(result)
    manager.async_abort(result["flow_id"])
    assert note(NO_ALARM) not in text
    assert note(HOT_WATER) not in text
    assert notes_in(text) == set()
    assert note(SILENT).split("{")[0] not in text


@pytest.mark.parametrize("limit", [ALARM_ONLY, HOLD_AND_ALARM])
def test_a_room_is_called_silent_only_while_vt_holds_its_rooms(limit: str) -> None:
    """Before, no room has told anything yet; while VT reloads, what was told may be gone."""
    found = house_by_hand([STRAIGHT_CIRCUIT])
    names = {"climate.plain": "Plain room"}
    now = named(found, view_of(FITS, PLAIN, names=names), limit)
    assert now[SILENT] == {"rooms": "Plain room"}
    assert (NEVER in now) is (limit == HOLD_AND_ALARM)
    before = named(found, view_of(FITS, PLAIN, names=names, handed_over=False), limit)
    assert not {SILENT, NEVER} & set(before)


async def test_while_vt_reloads_the_form_calls_no_room_silent(rig: Rig) -> None:
    regulated(rig)
    rig.zones.add("bath", hvac_action="idle")
    await running(rig, **{GUARD: True})
    said = note(SILENT, rooms="fake bath")
    assert said in (await shown(rig))[1]
    rig.zones.withdraw()
    assert note(SILENT).split("{")[0] not in (await shown(rig))[1]
    rig.zones.hand_over()
    assert said in (await shown(rig))[1]


# --- the texts, the settings' rows --------------------------------------------------------------


TICK_TEXTS = {
    "en": (
        "Keep the last valves open until the pump stops",
        "Smart Boiler closes these valves itself, up to 20 minutes after heating ends. Only valves "
        "VT regulates in percent; with relays and others a bypass is needed. If a valve does not "
        "close, an alarm names it.",
    ),
    "pl": (
        "Trzymaj ostatnie zawory otwarte do zatrzymania pompy",
        "Smart Boiler sam zamyka te zawory, do 20 minut po końcu grzania. Tylko zawory sterowane "
        "przez VT w procentach; przy przekaźnikach i innych potrzebne jest obejście. Gdy zawór się "
        "nie zamknie, wskaże go alarm.",
    ),
}


@pytest.mark.parametrize("where", FLOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_ticks_texts_are_the_plans_word_for_word(language: str, where: str) -> None:
    found = texts(language)[where]["step"]["mode"]
    label, description = TICK_TEXTS[language]
    assert found["data"][SWITCH] == label
    assert found["data_description"][SWITCH] == description
    assert len(description) <= 240


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_notes_name_the_tick_or_its_rooms_and_take_only_the_rooms(language: str) -> None:
    found = {key: note(key, language) for key in NOTES}
    for key in (NO_FLAME, SELDOM, BYPASS, NO_ROOM):
        assert TICK_TEXTS[language][0] in found[key], key
    heating = texts(language)["options"]["step"]["heating"]["data"]
    assert heating[Signal.FLAME.value] in found[NO_FLAME]  # by the name its own form gives it
    assert heating["bypass"] in found[BYPASS]
    assert {key: re.findall(r"{(\w+)}", text) for key, text in found.items()} == {
        NO_FLAME: [],
        SELDOM: [],
        LEFT_OUT: ["rooms"],
        BYPASS: [],
        NO_ROOM: [],
    }


def test_the_settings_rows_know_the_field() -> None:
    """The page's settings, the journal of changes and the state lines read ``SETTINGS``."""
    row = {s.field: s for s in flow.SETTINGS}[f"control.{SWITCH}"]
    assert (row.group, row.step, row.default, row.entity) == ("mode", "mode", False, False)


def test_it_is_kept_by_restore_advanced_defaults() -> None:
    """As the least pause: what protects the boiler is not taken away by it."""
    found: dict[str, Any] = {"control": {SWITCH: True, "off_setpoint": 12.0}}
    flow.restore_advanced_defaults(found)
    assert found["control"] == {SWITCH: True}
