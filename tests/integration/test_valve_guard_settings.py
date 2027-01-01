"""W61 (``docs/en/development/plans/plan-w61-enough-flow.md``, "The settings", R8, R9; the contract
``research/2026-12-31-plan-w61/contract-wave2.md``, 4.2): "Start only with enough valves open" in
"Control mode", at both levels and at setup.

Written from the plan and the contract, not from the code. The switch is off by default and shown
where a control mode is picked and VT asks a central boiler decider — or a guard is already stored
as on, so that an older VT put back cannot take the protection away; hidden, what is stored stays
and is not judged. Switched on, the form shows itself again with the sums X and Y, the opening time
T (only where a room has a relay) and the wait W, each from the stored value, else 50, 25, 3 and 2
(10 where a room has a relay, set once, when the guard is first switched on). The bounds are the
parser's own (``guard_problem``): each refusal on its own field. The switch itself is refused where
no room can tell its opening. Notes — named, not refused — sit in one placeholder of the form's
description, in Home Assistant's language.
"""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
import json
import math
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import InvalidData
from homeassistant.helpers import selector

from custom_components.vtherm_smart_boiler import config_flow as flow

from . import control_chain
from .guard_support import (
    ALARM_ONLY,
    CHOICES,
    DEFAULTS,
    HOLD_AND_ALARM,
    INVALID_ISSUE,
    KEYS,
    NUMBERS,
    OPENING,
    START,
    STOP,
    SWITCH,
    WAIT,
    Tried,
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
from .harness import FakeZones, vt_central_settings
from .test_control import (  # the rig fixture comes with them
    STRAIGHT_CIRCUIT,
    Rig,
    add_current_entry,
    options,
    rig,  # noqa: F401
    set_up,
    without_control,
)
from .test_outdoor_cutoff_settings import setup_at_mode

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

TEXTS = Path(__file__).parents[2] / "custom_components/vtherm_smart_boiler/translations"


def valves(rig: Rig, *openings: int | str, **settings: Any) -> None:
    """The one room of the rig tells its opening: valves VT regulates or drives."""
    kind = settings.pop("kind", "over_valve")
    rig.zones.give_valves("living", list(openings) or [40], kind=kind)
    if settings:
        rig.zones.configure("living", **settings)


def relay(rig: Rig, **settings: Any) -> None:
    """The one room of the rig is switched by a relay."""
    rig.zones.give_relays("living", ["off"])
    if settings:
        rig.zones.configure("living", **settings)


def plain_room(rig: Rig) -> str:
    """A room that can never tell an opening (a plain ``over_climate``)."""
    return rig.zones.add("bath", hvac_action="idle")


async def fields_and_values(rig: Rig) -> tuple[list[str], dict[str, Any]]:
    form = await open_mode(rig)
    found = (fields_of(form), control_chain.form_values(form))
    abort_open(rig)
    return found


async def notes(rig: Rig) -> str:
    form = await open_mode(rig)
    text = guard_text(form)
    abort_open(rig)
    return text


# --- shown and hidden ----------------------------------------------------------------------------


@pytest.mark.parametrize("level", ["simple", "advanced"])
async def test_the_switch_is_hidden_where_vt_asks_no_decider(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, level: str
) -> None:
    asks_decider(monkeypatch, False)
    valves(rig)
    entry_options = options(rig.zones) | {"level": level}
    await set_up(rig, add_current_entry(rig, entry_options))
    names, _values = await fields_and_values(rig)
    assert not {SWITCH, *NUMBERS} & set(names)


@pytest.mark.parametrize("level", ["simple", "advanced"])
async def test_the_switch_is_shown_off_where_vt_asks_a_decider(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, level: str
) -> None:
    asks_decider(monkeypatch, True)
    valves(rig)
    await set_up(rig, add_current_entry(rig, options(rig.zones) | {"level": level}))
    names, values = await fields_and_values(rig)
    assert SWITCH in names
    assert values[SWITCH] == ALARM_ONLY  # alarm only at first: the cautious default
    assert not set(NUMBERS) & set(names)  # the numbers appear once it is on


async def test_the_switch_comes_after_the_cutoffs_fields(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig)
    names, _ = await fields_and_values(rig)
    assert names.index(SWITCH) > names.index("outdoor_cutoff")
    assert names.index(SWITCH) > names.index("outdoor_cutoff_band")


async def test_the_switch_is_shown_beside_a_cutoff_that_is_off(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig, outdoor_cutoff=False)
    names, _ = await fields_and_values(rig)
    assert names.index(SWITCH) > names.index("outdoor_cutoff")


async def test_a_guard_stored_as_on_is_shown_though_vt_asks_no_decider(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An older VT put back must not take the boiler's protection away: the stored guard shows,
    with its numbers, goes on acting and can be switched off."""
    asks_decider(monkeypatch, False)
    valves(rig)
    await running(rig, **{SWITCH: True, START: 60, STOP: 30, WAIT: 5})
    names, values = await fields_and_values(rig)
    assert {SWITCH, START, STOP, WAIT} <= set(names)
    assert (values[SWITCH], values[START], values[STOP], values[WAIT]) == (
        HOLD_AND_ALARM,
        60,
        30,
        5,
    )


async def test_a_guard_stored_as_on_can_be_switched_off_where_vt_asks_no_decider(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, False)
    valves(rig)
    await running(rig, **{SWITCH: True, START: 60, STOP: 30, WAIT: 5})
    tried = await try_mode(rig, **{SWITCH: False})
    assert tried.saved
    assert stored(rig) == {SWITCH: False, START: 60, STOP: 30, WAIT: 5}
    names, _ = await fields_and_values(rig)
    assert SWITCH not in names  # and, off, hidden again: VT asks none


async def test_a_guard_stored_as_off_is_hidden_where_vt_asks_none(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, False)
    valves(rig)
    await running(rig, **{SWITCH: False, START: 60})
    names, _ = await fields_and_values(rig)
    assert SWITCH not in names


async def test_monitoring_only_hides_it_and_keeps_what_is_stored_unjudged(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No write path, no control mode: nothing to hold. A stored guard — even one that cannot be
    used — stays as it is, is never judged, raises no issue."""
    asks_decider(monkeypatch, True)
    bad = {"control": {SWITCH: True, START: "high", STOP: math.nan}}
    entry = add_current_entry(rig, without_control(options(rig.zones)) | bad)
    await set_up(rig, entry)
    names, _ = await fields_and_values(rig)
    assert not {SWITCH, *NUMBERS} & set(names)
    tried = await try_mode(rig, control_mode="monitor")
    assert tried.saved
    assert repr(dict(entry.options["control"])) == repr(bad["control"])
    assert issue(rig) is None


async def test_picking_monitoring_only_in_the_form_hides_the_guard_and_refuses_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A control mode first, the guard's numbers past the gap — then monitoring only chosen: the
    hidden numbers are kept and not refused."""
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig, **{SWITCH: True, START: 50, STOP: 25})
    before = copy.deepcopy(dict(rig.entry.options["control"]))
    tried = await try_mode(rig, control_mode="monitor", **{STOP: 49})
    assert tried.saved
    assert {k: rig.entry.options["control"].get(k) for k in KEYS if k in before} == {
        k: before[k] for k in KEYS if k in before
    }


# --- switching it on ------------------------------------------------------------------------------


async def test_switched_on_it_shows_again_with_the_sums_and_the_wait(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No relay room: no opening time; the start values 50, 25 and a wait of 2 minutes."""
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig)
    manager = rig.hass.config_entries.options
    form = await open_mode(rig)
    result = await manager.async_configure(
        form["flow_id"], control_chain.form_values(form) | {SWITCH: HOLD_AND_ALARM}
    )
    assert result["step_id"] == "mode"
    assert not result.get("errors")
    names = fields_of(result)
    assert {SWITCH, START, STOP, WAIT} <= set(names)
    assert OPENING not in names
    values = control_chain.form_values(result)
    assert (values[SWITCH], values[START], values[STOP], values[WAIT]) == (
        HOLD_AND_ALARM,
        50,
        25,
        2,
    )
    abort_open(rig)


async def test_a_room_with_a_relay_adds_the_opening_time_and_a_wait_of_ten(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    relay(rig)
    await running(rig, **{SWITCH: True})
    names, values = await fields_and_values(rig)
    assert {START, STOP, OPENING, WAIT} <= set(names)
    assert (values[START], values[STOP], values[OPENING], values[WAIT]) == (50, 25, 3, 10)


async def test_a_relay_in_a_room_outside_the_boiler_on_purpose_counts_too(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The opening time is asked where one of the plugin's rooms, or one left outside the boiler
    on purpose, has a relay."""
    asks_decider(monkeypatch, True)
    valves(rig)
    bypass = rig.zones.add("bypass", hvac_action="idle")
    rig.zones.give_relays("bypass", ["off"])
    rig.zones.configure("bypass", used_by_controls_central_boiler=False)
    circuit = STRAIGHT_CIRCUIT | {"outside_boiler": [bypass]}
    entry = add_current_entry(
        rig, with_guard(options(rig.zones) | {"circuits": [circuit]}, **{SWITCH: True})
    )
    await set_up(rig, entry)
    names, values = await fields_and_values(rig)
    assert OPENING in names
    assert values[WAIT] == 10


async def test_without_a_relay_the_opening_time_stays_hidden_though_stored(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig, **{SWITCH: True, OPENING: 7})
    names, _ = await fields_and_values(rig)
    assert OPENING not in names
    tried = await try_mode(rig)
    assert tried.saved
    assert stored(rig)[OPENING] == 7  # kept, unused


async def test_the_stored_numbers_are_the_start_values(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    relay(rig)
    await running(rig, **{SWITCH: True, START: 70, STOP: 30, OPENING: 5, WAIT: 7})
    _names, values = await fields_and_values(rig)
    assert (values[START], values[STOP], values[OPENING], values[WAIT]) == (70, 30, 5, 7)


async def test_switching_on_writes_the_defaults_once_and_the_wait_does_not_follow_a_later_relay(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The plan: W's start value is set when the guard is switched on. With valves alone it is 2;
    a relay room added later does not change it — the stored 2 is what the form then shows."""
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig)
    tried = await try_mode(rig, **{SWITCH: True})
    assert tried.saved
    held = stored(rig)
    assert held[SWITCH] is True
    assert (held[START], held[STOP], held[WAIT]) == (50, 25, 2)
    assert held.get(OPENING, 3) == 3
    relay(rig)  # a room with a relay comes
    names, values = await fields_and_values(rig)
    assert OPENING in names
    assert values[WAIT] == 2
    assert (values[START], values[STOP]) == (50, 25)


async def test_switching_on_beside_a_relay_room_stores_a_wait_of_ten(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    relay(rig)
    await running(rig)
    tried = await try_mode(rig, **{SWITCH: True})
    assert tried.saved
    held = stored(rig)
    assert (held[START], held[STOP], held[OPENING], held[WAIT]) == (50, 25, 3, 10)


async def test_the_wait_is_not_set_again_once_the_relay_room_goes(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    relay(rig)
    await running(rig, **{SWITCH: True, WAIT: 10})
    valves(rig)  # the relay room is gone
    _names, values = await fields_and_values(rig)
    assert values[WAIT] == 10


# --- unchanged means unchanged --------------------------------------------------------------------


def but_for_the_mode(options: Mapping[str, Any]) -> dict[str, Any]:
    """The options without the control mode, which the rig's entry, as an older one, does not hold
    and the form writes at its first save."""
    left = copy.deepcopy(dict(options))
    left["boiler"] = {k: v for k, v in left["boiler"].items() if k != "control_mode"}
    return left


async def test_the_form_saved_unchanged_with_the_guard_off_writes_no_key(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    valves(rig)
    entry = await running(rig)
    before = copy.deepcopy(dict(entry.options))
    tried = await try_mode(rig)
    assert tried.saved
    assert but_for_the_mode(entry.options) == but_for_the_mode(before)
    assert stored(rig) == {}


async def test_the_form_saved_unchanged_with_the_guard_on_changes_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    relay(rig)
    entry = await running(rig, **{SWITCH: True, START: 70, STOP: 30, OPENING: 5, WAIT: 7})
    before = copy.deepcopy(dict(entry.options))
    tried = await try_mode(rig)
    assert tried.saved
    assert but_for_the_mode(entry.options) == but_for_the_mode(before)


async def test_the_form_saved_unchanged_where_it_is_hidden_changes_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, False)
    valves(rig)
    entry = await running(rig, **{SWITCH: False, START: 60, STOP: 100, WAIT: 99})
    before = copy.deepcopy(dict(entry.options))
    tried = await try_mode(rig)
    assert tried.saved
    assert but_for_the_mode(entry.options) == but_for_the_mode(before)


# --- switching it off -----------------------------------------------------------------------------


async def test_switched_off_the_numbers_stay_stored_and_hidden(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    relay(rig)
    await running(rig, **{SWITCH: True, START: 70, STOP: 30, OPENING: 5, WAIT: 7})
    tried = await try_mode(rig, **{SWITCH: False})
    assert tried.saved
    assert stored(rig) == {SWITCH: False, START: 70, STOP: 30, OPENING: 5, WAIT: 7}
    names, values = await fields_and_values(rig)
    assert not set(NUMBERS) & set(names)
    assert values[SWITCH] == ALARM_ONLY


async def test_switched_off_a_pair_that_cannot_be_used_is_no_refusal(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A stored guard whose numbers cannot be used is shown as on; the user switches it off: the
    hidden numbers are neither checked nor refused."""
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig, **{SWITCH: True, START: 50, STOP: 50})
    tried = await try_mode(rig, **{SWITCH: False})
    assert tried.saved
    assert stored(rig) == {SWITCH: False, START: 50, STOP: 50}


async def test_switched_on_again_it_shows_the_stored_numbers_and_judges_them_once_visible(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig, **{SWITCH: False, START: 70, STOP: 30, WAIT: 5})
    manager = rig.hass.config_entries.options
    form = await open_mode(rig)
    result = await manager.async_configure(
        form["flow_id"], control_chain.form_values(form) | {SWITCH: HOLD_AND_ALARM}
    )
    values = control_chain.form_values(result)
    assert (values[START], values[STOP], values[WAIT]) == (70, 30, 5)
    assert not result.get("errors")
    abort_open(rig)
    tried = await try_mode(rig, **{SWITCH: True, STOP: 65})
    assert not tried.saved
    assert STOP in tried.refused_on
    assert stored(rig) == {SWITCH: False, START: 70, STOP: 30, WAIT: 5}


# --- every refusal on its field -------------------------------------------------------------


@pytest.mark.parametrize(
    ("field", "value"),
    [
        (START, 19.9),
        (START, 100.1),
        (START, 0),
        (START, -50),
        (START, 1000),
        (START, "half"),
        (START, math.nan),
        (START, math.inf),
        (STOP, 4.9),
        (STOP, 0),
        (STOP, -5),
        (STOP, 41),  # X - 9
        (STOP, 45),
        (STOP, 50),  # equal to X
        (STOP, 60),  # above X
        (STOP, "low"),
        (STOP, math.nan),
        (OPENING, -0.1),
        (OPENING, 10.1),
        (OPENING, 60),
        (OPENING, "slow"),
        (OPENING, math.nan),
        (WAIT, 0.9),
        (WAIT, 0),
        (WAIT, 15.1),
        (WAIT, 120),
        (WAIT, "long"),
        (WAIT, math.inf),
    ],
    ids=repr,
)
async def test_each_number_is_refused_on_its_own_field_and_nothing_is_saved(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, field: str, value: Any
) -> None:
    asks_decider(monkeypatch, True)
    relay(rig)
    entry = await running(rig)
    before = copy.deepcopy(dict(entry.options))
    tried = await try_mode(rig, **{SWITCH: True, field: value})
    assert not tried.saved
    assert field in tried.refused_on
    assert dict(entry.options) == before
    assert not rig.hass.config_entries.options.async_progress()


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({START: 30}, STOP),  # the default Y, 25, is above X - 10
        ({START: 20}, STOP),
        ({STOP: 45}, STOP),
        ({START: 25, STOP: 50}, START),  # swapped: X under its bottom... or Y above X
    ],
    ids=repr,
)
async def test_y_too_close_to_x_is_refused_on_y(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, changes: dict[str, Any], field: str
) -> None:
    """The gap is the form's own check, beside the boxes: its error is on Y."""
    asks_decider(monkeypatch, True)
    valves(rig)
    entry = await running(rig)
    before = copy.deepcopy(dict(entry.options))
    tried = await try_mode(rig, **{SWITCH: True} | changes)
    assert not tried.saved
    assert tried.refused_on & {START, STOP}
    assert dict(entry.options) == before


@pytest.mark.parametrize(
    "answered",
    [
        {START: 20, STOP: 5},
        {START: 20, STOP: 10},  # Y at X - 10 at X's bottom
        {START: 100, STOP: 90},
        {START: 50, STOP: 40},  # Y at X - 10
        {START: 22.5, STOP: 10.5},  # off the step of 5: the bounds alone refuse
        {OPENING: 0},
        {OPENING: 10},
        {WAIT: 1},
        {WAIT: 15},
    ],
    ids=repr,
)
async def test_a_number_on_a_bound_is_taken_and_stored_as_it_was_given(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, answered: dict[str, Any]
) -> None:
    asks_decider(monkeypatch, True)
    relay(rig)
    await running(rig)
    tried = await try_mode(rig, **{SWITCH: True} | answered)
    assert tried.saved, tried.refused_on
    held = stored(rig)
    for key, value in answered.items():
        assert held[key] == pytest.approx(value)
    assert issue(rig) is None


async def test_the_switch_is_refused_where_no_room_can_tell_its_opening(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every room a plain ``over_climate``: calling alone, none would ever get heat."""
    asks_decider(monkeypatch, True)
    entry = await running(rig)  # the rig's one room has no type
    before = copy.deepcopy(dict(entry.options))
    tried = await try_mode(rig, **{SWITCH: True})
    assert not tried.saved
    assert SWITCH in tried.refused_on
    assert dict(entry.options) == before


async def test_the_switch_is_taken_once_one_room_can_tell_and_not_before(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig)
    assert not (await try_mode(rig, **{SWITCH: True})).saved
    plain_room(rig)
    assert not (await try_mode(rig, **{SWITCH: True})).saved
    valves(rig)
    assert (await try_mode(rig, **{SWITCH: True})).saved
    assert stored(rig)[SWITCH] is True


async def test_the_switch_off_is_never_refused_for_want_of_a_room(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, **{SWITCH: True, START: 50, STOP: 25})
    tried = await try_mode(rig, **{SWITCH: False})
    assert tried.saved


async def test_a_stored_guard_with_no_room_that_tells_is_still_shown(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A room leaves VT, or none ever told: the stored guard stays on the form (its protection is
    not taken away by a form that hides it)."""
    asks_decider(monkeypatch, True)
    await running(rig, **{SWITCH: True})
    names, values = await fields_and_values(rig)
    assert SWITCH in names
    assert values[SWITCH] == HOLD_AND_ALARM


async def test_a_refusal_names_no_number_of_another_field_and_leaves_the_form_open(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig, **{SWITCH: True})
    tried = await try_mode(rig, **{STOP: 45})
    assert not tried.saved
    assert tried.result.get("step_id") == "mode"
    assert tried.refused_on <= {START, STOP}


# --- the errors' texts ----------------------------------------------------------------------


def _error_texts(flow_name: str, language: str) -> dict[str, str]:
    return json.loads((TEXTS / f"{language}.json").read_text(encoding="utf-8"))[flow_name]["error"]


@pytest.mark.parametrize("language", ["en", "pl"])
async def test_every_refusal_has_a_text_whose_placeholders_the_form_fills(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, language: str
) -> None:
    """A clear message: each error code the form raises for the guard has a text in both
    languages, and every ``{name}`` in it is a description placeholder the form gives."""
    asks_decider(monkeypatch, True)
    await running(rig)  # the rig's one room has no type: the switch itself is refused
    refused: list[Tried] = [await try_mode(rig, **{SWITCH: True})]
    valves(rig)
    for changes in ({STOP: 45}, {START: 30}, {STOP: 50}):
        refused.append(await try_mode(rig, **{SWITCH: True} | changes))
    texts = _error_texts("options", language)
    codes = 0
    for tried in refused:
        assert not tried.saved
        for code in (tried.result.get("errors") or {}).values():
            codes += 1
            assert texts.get(code, "").strip(), (language, code)
            named = set(re.findall(r"{(\w+)}", texts[code]))
            assert named <= set(tried.result["description_placeholders"]), (code, named)
    assert codes >= 2  # the switch's refusal and the gap's, each with a code of its own


# --- the notes ------------------------------------------------------------------------------


def clean_house(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    asks_decider(monkeypatch, True)
    valves(rig, 40, kind="over_climate_valve", cycle_min=10)


async def test_nothing_is_said_of_a_house_nothing_applies_to_and_the_same_with_the_guard_off(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only what applies now; the limit's own notes nothing with the choice "alarm only": a house
    with a room that cannot reach X, a plain room and a bypass says only that a bypass needs
    neither the limit nor the alarm — the text is the clean house's and that one line, none of
    the rooms' notes. The clean house has its pump signal mapped: with none, the form says the
    alarm cannot come."""
    from custom_components.vtherm_smart_boiler.core.signals import Signal

    from .harness import BOILER_ENTITIES

    clean_house(rig, monkeypatch)
    entry = await running(rig)
    mapped = copy.deepcopy(dict(entry.options))
    mapped["signals"][Signal.PUMP_RUNNING.value] = BOILER_ENTITIES[Signal.PUMP_RUNNING]
    rig.hass.states.async_set(BOILER_ENTITIES[Signal.PUMP_RUNNING], "on")
    rig.hass.config_entries.async_update_entry(entry, options=mapped)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    quiet = await notes(rig)
    plain_room(rig)
    rig.zones.configure("living", max_opening_degrees="10")
    entry_options = dict(entry.options) | {"boiler": {**entry.options["boiler"], "bypass": True}}
    rig.hass.config_entries.async_update_entry(entry, options=entry_options)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    text = await notes(rig)
    bypass_note = words("en", "selector", "mode_note", "options", "guard_note_bypass")
    assert bypass_note in text
    assert " ".join(text.replace(f"- {bypass_note}", "").split()) == " ".join(quiet.split())
    assert "never tell how far" not in text  # the alarm's note on silent rooms: none with a bypass


async def test_a_room_whose_valves_cannot_reach_x_is_named_and_gone_once_they_can(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    clean_house(rig, monkeypatch)
    await running(rig, **{SWITCH: True})
    clean = await notes(rig)
    name = rig.zones.thermostats["living"].name
    entity = rig.zones.entities["living"]
    rig.zones.configure("living", max_opening_degrees="30")  # 30 < 50
    text = await notes(rig)
    assert text != clean
    assert names_room(text, entity, name)
    rig.zones.configure("living", max_opening_degrees="80")  # 80 >= 50
    assert await notes(rig) == clean
    rig.zones.configure("living", max_opening_degrees="50")  # equal: reaches
    assert await notes(rig) == clean


async def test_the_valves_of_a_room_are_added_before_the_reach_is_judged(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    valves(rig, 40, 40, kind="over_climate_valve", cycle_min=10)
    await running(rig, **{SWITCH: True})
    clean = await notes(rig)
    rig.zones.configure("living", max_opening_degrees="30,30")  # 60 >= 50
    assert await notes(rig) == clean
    rig.zones.configure("living", max_opening_degrees="20,20")  # 40 < 50
    assert await notes(rig) != clean


@pytest.mark.parametrize("text", ["abc", "30,x", "0", "150", "-5"])
async def test_a_largest_opening_that_cannot_be_read_names_the_room_too(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, text: str
) -> None:
    """A text it cannot read counts as 100 — it may reach X — and is named, so that the user can
    look at it."""
    clean_house(rig, monkeypatch)
    await running(rig, **{SWITCH: True})
    clean = await notes(rig)
    rig.zones.configure("living", max_opening_degrees=text)
    found = await notes(rig)
    assert found != clean
    assert names_room(found, rig.zones.entities["living"], rig.zones.thermostats["living"].name)


async def test_a_room_that_never_tells_its_opening_is_named_and_gone_once_none_is(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    clean_house(rig, monkeypatch)
    await running(rig, **{SWITCH: True})
    clean = await notes(rig)
    entity = plain_room(rig)
    text = await notes(rig)
    assert text != clean
    assert names_room(text, entity, rig.zones.thermostats["bath"].name)
    rig.zones.give_valves("bath", 40)  # it tells now
    assert await notes(rig) == clean


async def test_a_room_whose_cycle_is_not_longer_than_the_opening_time_is_named(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    relay(rig, cycle_min=10)
    await running(rig, **{SWITCH: True, OPENING: 3, WAIT: 10})
    clean = await notes(rig)
    for cycle, named in ((3, True), (2, True), (5, False), (10, False)):
        rig.zones.configure("living", cycle_min=cycle)
        text = await notes(rig)
        assert (text != clean) is named, cycle
        if named:
            entity = rig.zones.entities["living"]
            assert names_room(text, entity, rig.zones.thermostats["living"].name)


async def test_the_cycle_is_judged_against_the_opening_time_that_counts_now(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With VT's activation delay above 0 it is the opening time (at most 5 minutes): a cycle of
    4 minutes is shorter than a delay of 5."""
    asks_decider(monkeypatch, True)
    relay(rig, cycle_min=4)
    await running(rig, **{SWITCH: True, OPENING: 1, WAIT: 10})
    with_field = await notes(rig)  # T 1 minute: 4 > 1
    rig.zones.stand_in.entry_infos = vt_central_settings(central_boiler_activation_delay_sec=300)
    with_vt = await notes(rig)  # T 5 minutes: 4 <= 5
    assert with_vt != with_field
    assert names_room(with_vt, rig.zones.entities["living"], rig.zones.thermostats["living"].name)


async def test_which_opening_time_counts_is_told_and_follows_vts_delay(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The longer of VT's delay (at most 5 minutes of it) and the field counts: VT's short delay
    changes nothing beside the field's 3 minutes; a longer one is told; beyond 5 minutes it is
    counted as 5. (The table of notes is ``test_valve_guard_opening_time.py``'s.)"""
    asks_decider(monkeypatch, True)
    relay(rig, cycle_min=10)
    await running(rig, **{SWITCH: True, OPENING: 3, WAIT: 10})
    seen: dict[int | None, str] = {}
    for delay in (None, 0, 60, 150, 240, 300, 420):
        settings = vt_central_settings(central_boiler_activation_delay_sec=delay)
        rig.zones.stand_in.entry_infos = settings
        seen[delay] = await notes(rig)
    assert seen[0] == seen[None]  # VT tells none: the field counts, as at 0
    assert seen[60] == seen[0]  # VT's is shorter than the field: the field counts
    assert seen[150] == seen[0]
    assert seen[240] != seen[150]  # longer than the field: VT's counts
    assert seen[300] != seen[240]
    assert seen[420] == seen[300]  # counted up to 5 minutes


async def test_a_circuit_asking_by_an_entity_and_not_ticked_is_named_and_gone_once_ticked(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    clean_house(rig, monkeypatch)
    living = rig.zones.entities["living"]
    main = STRAIGHT_CIRCUIT | {"zones": [living]}
    tank = {
        "id": "tank",
        "name": "Hot tank",
        "control": "separate",
        "request_entity": "input_boolean.tank_asks",
        "zones": [],
    }
    rig.hass.states.async_set("input_boolean.tank_asks", "off")
    entry = add_current_entry(
        rig, with_guard(options(rig.zones) | {"circuits": [main, tank]}, **{SWITCH: True})
    )
    await set_up(rig, entry)
    text = await notes(rig)
    assert "hot tank" in text.lower()
    ticked = [main, tank | {"own_way": True}]
    rig.hass.config_entries.async_update_entry(
        entry, options=dict(entry.options) | {"circuits": ticked}
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert "hot tank" not in (await notes(rig)).lower()
    both = [main, tank | {"own_way": True, "own_way_entity": "binary_sensor.tank_way"}]
    rig.hass.config_entries.async_update_entry(
        entry, options=dict(entry.options) | {"circuits": both}
    )
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert "hot tank" not in (await notes(rig)).lower()


@pytest.mark.parametrize("stored_tick", ["yes", 1, None, False])
async def test_a_tick_that_is_not_a_yes_counts_as_not_ticked_for_the_note(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, stored_tick: Any
) -> None:
    clean_house(rig, monkeypatch)
    living = rig.zones.entities["living"]
    main = STRAIGHT_CIRCUIT | {"zones": [living]}
    tank = {
        "id": "tank",
        "name": "Hot tank",
        "control": "separate",
        "request_entity": "input_boolean.tank_asks",
        "own_way": stored_tick,
        "zones": [],
    }
    entry = add_current_entry(
        rig, with_guard(options(rig.zones) | {"circuits": [main, tank]}, **{SWITCH: True})
    )
    await set_up(rig, entry)
    assert "hot tank" in (await notes(rig)).lower()


async def test_a_short_wait_with_a_relay_is_noted_and_gone_at_ten_minutes(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Under 10 minutes with a relay the starts of fact 36 are real: a note, not a refusal."""
    asks_decider(monkeypatch, True)
    relay(rig, cycle_min=15)
    entry = await running(rig, **{SWITCH: True, OPENING: 3, WAIT: 10})
    clean = await notes(rig)
    for wait in (1, 5, 9):
        rig.hass.config_entries.async_update_entry(
            entry, options=with_guard(dict(entry.options), **{WAIT: wait})
        )
        await rig.hass.async_block_till_done(wait_background_tasks=True)
        assert await notes(rig) != clean, wait
        tried = await try_mode(rig, **{SWITCH: True})
        assert tried.saved, wait  # named, not refused
    for wait in (10, 12, 15):
        rig.hass.config_entries.async_update_entry(
            entry, options=with_guard(dict(entry.options), **{WAIT: wait})
        )
        await rig.hass.async_block_till_done(wait_background_tasks=True)
        assert await notes(rig) == clean, wait


async def test_a_wait_shorter_than_the_opening_time_is_noted(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    relay(rig, cycle_min=15)
    # The wait the form advises is the opening time plus 7 minutes, at most 15: with an opening
    # time of 10 minutes 15 is clean and anything under it is named (the table is
    # ``test_valve_guard_advised_wait.py``'s).
    entry = await running(rig, **{SWITCH: True, OPENING: 10, WAIT: 15})
    clean = await notes(rig)  # 15 = the advised wait: not shorter
    for wait in (14, 10, 9, 5):
        rig.hass.config_entries.async_update_entry(
            entry, options=with_guard(dict(entry.options), **{OPENING: 10, WAIT: wait})
        )
        await rig.hass.async_block_till_done(wait_background_tasks=True)
        assert await notes(rig) != clean, wait  # shorter than T plus 7 minutes


async def test_a_short_wait_with_valves_alone_is_no_note(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With valves in percent 2 minutes are enough: no relay, no note of the wait."""
    clean_house(rig, monkeypatch)
    entry = await running(rig, **{SWITCH: True, WAIT: 5})
    clean = await notes(rig)
    for wait in (1, 2, 15):
        rig.hass.config_entries.async_update_entry(
            entry, options=with_guard(dict(entry.options), **{WAIT: wait})
        )
        await rig.hass.async_block_till_done(wait_background_tasks=True)
        assert await notes(rig) == clean, wait


async def test_a_bypass_or_low_loss_header_is_told_that_the_guard_is_not_needed(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    clean_house(rig, monkeypatch)
    entry = await running(rig, **{SWITCH: True})
    clean = await notes(rig)
    boiler = dict(entry.options["boiler"])
    for ticked, told in ((True, True), (False, False), (None, False)):
        new = (
            {**boiler, "bypass": ticked}
            if ticked is not None
            else {k: v for k, v in boiler.items() if k != "bypass"}
        )
        rig.hass.config_entries.async_update_entry(
            entry, options=dict(entry.options) | {"boiler": new}
        )
        await rig.hass.async_block_till_done(wait_background_tasks=True)
        assert (await notes(rig) != clean) is told, ticked
    tried = await try_mode(rig, **{SWITCH: True})
    assert tried.saved  # told, not refused


async def test_the_notes_come_in_the_users_language(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Polish where Home Assistant's language is Polish: the room named, a text that differs from
    the English one, no placeholder or key left in it."""
    clean_house(rig, monkeypatch)
    await running(rig, **{SWITCH: True})
    rig.zones.configure("living", max_opening_degrees="30")
    english = await notes(rig)
    rig.hass.config.language = "pl"
    polish = await notes(rig)
    assert polish
    assert polish != english
    assert names_room(polish, rig.zones.entities["living"], rig.zones.thermostats["living"].name)
    for text in (english, polish):
        assert "{" not in text
        assert "}" not in text
        assert not re.search(r"\b[a-z]+_[a-z_]+\b", text.replace(rig.zones.entities["living"], ""))


@pytest.mark.parametrize("language", ["en", "pl"])
async def test_no_note_is_left_blank_or_a_raw_key_when_the_translations_are_missing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, language: str
) -> None:
    """Where Home Assistant has no text at all (as the cut-off's hint): the form still opens,
    with no error and no crash."""
    from unittest.mock import AsyncMock, patch

    clean_house(rig, monkeypatch)
    await running(rig, **{SWITCH: True})
    rig.zones.configure("living", max_opening_degrees="30")
    rig.hass.config.language = language
    with patch(
        "custom_components.vtherm_smart_boiler.config_flow.async_get_translations",
        AsyncMock(return_value={}),
    ):
        form = await open_mode(rig)
    assert form["step_id"] == "mode"
    assert not form.get("errors")
    assert SWITCH in fields_of(form)
    abort_open(rig)


async def test_the_numbers_saved_come_back_on_the_form(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The cut-off's switch and numbers, then the guard's, as one form: what is saved is shown."""
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig)
    tried = await try_mode(rig, **{SWITCH: True, START: 60, STOP: 30})
    assert tried.saved
    assert stored(rig)[START] == 60
    form = await open_mode(rig)
    assert control_chain.form_values(form)[START] == 60
    abort_open(rig)


def test_the_repair_issue_is_named_in_both_languages() -> None:
    """The issue's texts, with the placeholders the plugin gives it (the stored values)."""
    for language in ("en", "pl"):
        texts = json.loads((TEXTS / f"{language}.json").read_text(encoding="utf-8"))["issues"]
        assert texts[INVALID_ISSUE]["title"].strip()
        assert texts[INVALID_ISSUE]["description"].strip()
        assert "{" not in texts[INVALID_ISSUE]["title"]


def test_the_settings_rows_know_every_new_field() -> None:
    """The page's settings, the journal of changes and the state lines read ``SETTINGS``."""
    rows = {s.field: s for s in flow.SETTINGS}
    for key in KEYS:
        row = rows[f"control.{key}"]
        assert (row.group, row.step) == ("mode", "mode"), key
        assert row.entity is False
    assert rows[f"control.{SWITCH}"].default is False
    assert rows[f"control.{START}"].default == DEFAULTS[START]
    assert rows[f"control.{STOP}"].default == DEFAULTS[STOP]
    assert rows[f"control.{OPENING}"].default == DEFAULTS[OPENING]
    assert rows[f"control.{WAIT}"].default == DEFAULTS[WAIT]
    assert rows[f"control.{OPENING}"].unit == "min"
    assert rows[f"control.{WAIT}"].unit == "min"
    assert rows["circuits.own_way"].default is False
    assert rows["circuits.own_way"].entity is False
    assert rows["circuits.own_way_entity"].entity is True
    assert rows["circuits.own_way"].group == rows["circuits.own_way_entity"].group == "circuit"


def test_the_guard_is_kept_by_restore_defaults_and_a_save_for_a_hand_back() -> None:
    assert not set(KEYS) & set(flow.CONTROL_ADVANCED_KEYS)
    stored_options = {"control": {SWITCH: True, START: 70, STOP: 30, "off_setpoint": 12.0}}
    flow.restore_advanced_defaults(stored_options)
    assert stored_options["control"] == {SWITCH: True, START: 70, STOP: 30}


async def test_no_issue_is_raised_by_the_form_for_a_value_it_refused(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig)
    tried = await try_mode(rig, **{SWITCH: True, STOP: 49})
    assert not tried.saved
    assert issue(rig) is None


# --- the setup ------------------------------------------------------------------------------


async def setup_mode_form(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch, *, asks: bool
) -> dict[str, Any]:
    """The setup at "Control mode" with a control mode picked: the cut-off's fields are shown,
    and the guard's switch where VT asks a decider."""
    asks_decider(monkeypatch, asks)
    zones.add("living", hvac_action="idle")
    zones.give_valves("living", 40)
    result = await setup_at_mode(hass)
    assert SWITCH not in fields_of(result)  # before a control mode is picked: none
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"control_mode": "full"}
    )


async def test_at_setup_the_switch_comes_with_the_control_mode_where_vt_asks_a_decider(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = await setup_mode_form(hass, zones, monkeypatch, asks=True)
    assert result["step_id"] == "mode"
    assert not result.get("errors")
    assert SWITCH in fields_of(result)
    assert control_chain.form_values(result)[SWITCH] == ALARM_ONLY
    assert not set(NUMBERS) & set(fields_of(result))
    hass.config_entries.flow.async_abort(result["flow_id"])


async def test_at_setup_the_switch_is_hidden_where_vt_asks_no_decider(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = await setup_mode_form(hass, zones, monkeypatch, asks=False)
    assert {"outdoor_cutoff"} <= set(fields_of(result))
    assert not {SWITCH, *NUMBERS} & set(fields_of(result))
    hass.config_entries.flow.async_abort(result["flow_id"])


async def test_at_setup_switched_on_it_shows_its_numbers_and_takes_the_defaults(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    flow_manager = hass.config_entries.flow
    result = await setup_mode_form(hass, zones, monkeypatch, asks=True)
    values = control_chain.form_values(result)
    result = await flow_manager.async_configure(
        result["flow_id"], values | {"control_mode": "full", SWITCH: HOLD_AND_ALARM}
    )
    assert result["step_id"] == "mode"
    assert not result.get("errors")
    assert {START, STOP, WAIT} <= set(fields_of(result))
    shown = control_chain.form_values(result)
    assert (shown[START], shown[STOP], shown[WAIT]) == (50, 25, 2)
    result = await flow_manager.async_configure(result["flow_id"], shown | {"control_mode": "full"})
    assert result["step_id"] == "name"  # taken: the setup goes on
    flow_manager.async_abort(result["flow_id"])


@pytest.mark.parametrize("changes", [{STOP: 45}, {START: 30}, {STOP: 50}, {STOP: 60}], ids=repr)
async def test_at_setup_a_bad_value_is_refused_in_the_same_form(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch, changes: dict[str, Any]
) -> None:
    flow_manager = hass.config_entries.flow
    result = await setup_mode_form(hass, zones, monkeypatch, asks=True)
    result = await flow_manager.async_configure(
        result["flow_id"],
        control_chain.form_values(result) | {"control_mode": "full", SWITCH: HOLD_AND_ALARM},
    )
    shown = control_chain.form_values(result)
    result = await flow_manager.async_configure(
        result["flow_id"], shown | {"control_mode": "full"} | changes
    )
    assert result["step_id"] == "mode"
    assert set(result["errors"]) & {START, STOP}
    flow_manager.async_abort(result["flow_id"])


@pytest.mark.parametrize(
    ("field", "value"), [(START, 19), (START, 101), (STOP, 4), (WAIT, 0), (WAIT, 16)], ids=repr
)
async def test_at_setup_a_number_outside_its_box_is_refused(
    hass: HomeAssistant,
    zones: FakeZones,
    monkeypatch: pytest.MonkeyPatch,
    field: str,
    value: Any,
) -> None:
    flow_manager = hass.config_entries.flow
    result = await setup_mode_form(hass, zones, monkeypatch, asks=True)
    result = await flow_manager.async_configure(
        result["flow_id"],
        control_chain.form_values(result) | {"control_mode": "full", SWITCH: HOLD_AND_ALARM},
    )
    shown = control_chain.form_values(result)
    refused: set[str] = set()
    try:
        result = await flow_manager.async_configure(
            result["flow_id"], shown | {"control_mode": "full", field: value}
        )
    except InvalidData as err:  # Home Assistant's own check of the field's box
        refused = set(err.schema_errors) | {str(part) for part in (err.path or [])}
    else:
        assert result["step_id"] == "mode"
        refused = set(result["errors"])
        flow_manager.async_abort(result["flow_id"])
    assert field in refused


async def test_at_setup_the_switch_is_refused_where_no_room_can_tell_its_opening(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    zones.add("living", hvac_action="idle")  # no type: a plain over_climate
    flow_manager = hass.config_entries.flow
    result = await setup_at_mode(hass)
    result = await flow_manager.async_configure(result["flow_id"], {"control_mode": "full"})
    values = control_chain.form_values(result)
    result = await flow_manager.async_configure(
        result["flow_id"], values | {"control_mode": "full", SWITCH: HOLD_AND_ALARM}
    )
    shown = control_chain.form_values(result)
    result = await flow_manager.async_configure(result["flow_id"], shown | {"control_mode": "full"})
    assert result["step_id"] == "mode"
    assert SWITCH in result["errors"]
    flow_manager.async_abort(result["flow_id"])


async def test_at_setup_going_back_to_monitoring_only_hides_the_guard_and_refuses_nothing(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    flow_manager = hass.config_entries.flow
    result = await setup_mode_form(hass, zones, monkeypatch, asks=True)
    result = await flow_manager.async_configure(
        result["flow_id"],
        control_chain.form_values(result) | {"control_mode": "full", SWITCH: HOLD_AND_ALARM},
    )
    shown = control_chain.form_values(result)
    result = await flow_manager.async_configure(
        result["flow_id"], shown | {"control_mode": "monitor", STOP: 50}
    )
    assert not result.get("errors")
    assert result["step_id"] == "name"
    flow_manager.async_abort(result["flow_id"])


# --- the field is a choice of two (2027-01-01: "alarm only" or "hold heating and alarm") ---------
#
# What is stored stays a bool — ``False``: alarm only, ``True``: hold and alarm — and the field is
# only a choice in the form: built as a list of two, answered in two words, shown from the stored
# bool. Offered only where VT 14 asks, as before.


def choice_of(result: dict[str, Any]) -> Any:
    """The selector the form puts on the limit's field."""
    for marker, validator in result["data_schema"].schema.items():
        if str(marker) == SWITCH:
            return validator
    raise AssertionError("the form has no field for the limit")


async def test_the_limits_field_is_a_list_of_two_with_its_own_words(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig)
    form = await open_mode(rig)
    found = choice_of(form)
    abort_open(rig)
    assert isinstance(found, selector.SelectSelector)
    listed = [o if isinstance(o, str) else o["value"] for o in found.config["options"]]
    assert listed == [ALARM_ONLY, HOLD_AND_ALARM]
    assert found.config["translation_key"] == "valve_guard"
    assert found.config["mode"] == "list"
    assert not found.config.get("multiple")


@pytest.mark.parametrize(
    ("before", "answer", "expected"),
    [
        (None, HOLD_AND_ALARM, True),
        (False, HOLD_AND_ALARM, True),
        (True, ALARM_ONLY, False),
        (True, HOLD_AND_ALARM, True),
        (False, ALARM_ONLY, False),
    ],
    ids=["first-hold", "off-hold", "hold-alarm-only", "hold-kept", "alarm-only-kept"],
)
async def test_each_answer_is_stored_as_the_bool(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    before: bool | None,
    answer: str,
    expected: bool,
) -> None:
    """Hold and alarm is stored as ``True``, alarm only as ``False`` — a real bool, never the
    word — whatever it was before."""
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig, **({} if before is None else {SWITCH: before}))
    keys_before = set(rig.entry.options["control"])
    tried = await try_mode(rig, **{SWITCH: answer})
    assert tried.saved
    control = rig.entry.options["control"]
    assert set(control) - keys_before <= set(KEYS)  # no new option is stored anywhere
    if expected is False and SWITCH not in control:
        return  # an "off" where nothing is stored is not written
    assert control[SWITCH] is expected


@pytest.mark.parametrize(
    ("stored_value", "shown"),
    [(True, HOLD_AND_ALARM), (False, ALARM_ONLY), (None, ALARM_ONLY)],
    ids=["true", "false", "never-stored"],
)
async def test_a_stored_bool_is_shown_as_its_choice(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, stored_value: bool | None, shown: str
) -> None:
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig, **({} if stored_value is None else {SWITCH: stored_value}))
    names, values = await fields_and_values(rig)
    assert SWITCH in names
    assert values[SWITCH] == shown
    assert values[SWITCH] in CHOICES


@pytest.mark.parametrize("junk", ["yes", "hold_and_alarm", 1, 0, [True], math.nan], ids=repr)
async def test_a_stored_value_that_is_no_bool_is_shown_as_alarm_only_and_never_crashes(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, junk: Any
) -> None:
    """Negative: only a stored ``True`` is "hold"; text, a number or a word of the form itself
    stored by mistake reads as alarm only, and the form still opens."""
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig, **{SWITCH: junk})
    names, values = await fields_and_values(rig)
    assert SWITCH in names  # a value stored is shown, to be mended
    assert values[SWITCH] == ALARM_ONLY


@pytest.mark.parametrize(
    "answer",
    ["maybe", "", "Hold_And_Alarm", "ALARM_ONLY", "true", "on", " alarm_only", "hold", None, 1, 0],
    ids=repr,
)
async def test_an_answer_that_is_neither_choice_is_refused_and_stores_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, answer: Any
) -> None:
    """Negative: anything but the two words — wrong case, a space, a word of the old switch, a
    number, nothing — is refused on the field, and what was stored stays as it was."""
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig, **{SWITCH: True, START: 60, STOP: 30, WAIT: 5})
    before = copy.deepcopy(dict(rig.entry.options["control"]))
    tried = await try_mode(rig, **{SWITCH: answer})
    assert not tried.saved
    assert SWITCH in tried.refused_on
    assert dict(rig.entry.options["control"]) == before


@pytest.mark.parametrize("raw", [True, False], ids=["true", "false"])
async def test_a_bool_is_no_answer_of_the_form_any_more(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, raw: bool
) -> None:
    """Negative: the old switch's answer, a bare bool, is refused by the form's own check (the
    field is a choice of two words now); the stored bool is the plugin's, not a reply."""
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig)
    manager = rig.hass.config_entries.options
    form = await open_mode(rig)
    answers = control_chain.form_values(form) | {SWITCH: raw}
    with pytest.raises(InvalidData):
        await manager.async_configure(form["flow_id"], answers)
    abort_open(rig)
    assert rig.entry.options["control"].get(SWITCH, False) is False


async def test_hidden_with_an_older_vt_nothing_is_asked_and_nothing_new_is_stored(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The choice is offered only where VT asks a decider: with an older VT the form has no such
    field, an answer for it is never sent, and saving stores no "hold" — the alarm works by
    itself, as ever."""
    asks_decider(monkeypatch, False)
    valves(rig)
    await running(rig)
    names, _ = await fields_and_values(rig)
    assert SWITCH not in names
    tried = await try_mode(rig, **{SWITCH: HOLD_AND_ALARM})  # not sent: the field is not shown
    assert tried.saved
    assert rig.entry.options["control"].get(SWITCH) is not True


@pytest.mark.parametrize("hold", [True, False], ids=["hold_and_alarm", "alarm_only"])
async def test_a_note_says_the_alarm_cannot_come_where_no_pump_signal_is_mapped(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hold: bool
) -> None:
    """Neither "pump running" nor "central heating active" is mapped: the low-flow alarm has no
    signal to go by and cannot come, and the form says so — under either choice. With one of the
    two mapped the note is gone; with both mapped too."""
    from custom_components.vtherm_smart_boiler.core.signals import Signal

    from .harness import BOILER_ENTITIES

    asks_decider(monkeypatch, True)
    valves(rig)
    entry = add_current_entry(rig, with_guard(options(rig.zones), **{SWITCH: hold}))
    await set_up(rig, entry)
    without = await notes(rig)
    assert without.strip()

    async def mapped(*signals: Signal) -> str:
        changed = copy.deepcopy(dict(entry.options))
        for signal in signals:
            changed["signals"][signal.value] = BOILER_ENTITIES[signal]
            rig.hass.states.async_set(BOILER_ENTITIES[signal], "on")
        rig.hass.config_entries.async_update_entry(entry, options=changed)
        await rig.hass.async_block_till_done()
        return await notes(rig)

    with_pump = await mapped(Signal.PUMP_RUNNING)
    assert with_pump != without
    assert len(with_pump) < len(without)
    with_ch = await mapped(Signal.CH_ACTIVE)
    assert with_ch == with_pump or len(with_ch) < len(without)
    assert with_ch != without
    both = await mapped(Signal.PUMP_RUNNING, Signal.CH_ACTIVE)
    assert both != without
    assert len(both) < len(without)


def words(language: str, *path: str) -> Any:
    found: Any = json.loads((TEXTS / f"{language}.json").read_text(encoding="utf-8"))
    for part in path:
        found = found[part]
    return found


@pytest.mark.parametrize(
    ("language", "alarm_only", "hold_and_alarm"),
    [
        ("en", "No, alarm only", "Yes, hold heating and alarm"),
        ("pl", "Nie, tylko alarm", "Tak, blokada i alarm"),
    ],
)
def test_both_languages_word_the_two_choices(
    language: str, alarm_only: str, hold_and_alarm: str
) -> None:
    options = words(language, "selector", "valve_guard", "options")
    assert options == {ALARM_ONLY: alarm_only, HOLD_AND_ALARM: hold_and_alarm}


@pytest.mark.parametrize("flow_name", ["config", "options"])
@pytest.mark.parametrize(
    ("language", "label", "topic"),
    [
        ("en", "Start only with enough valves open", "bypass"),
        ("pl", "Start dopiero przy otwartych zaworach", "obejś"),
    ],
)
def test_the_fields_label_is_kept_and_its_help_tells_both_choices(
    flow_name: str, language: str, label: str, topic: str
) -> None:
    """The name and the key stay; the help names the alarm and the hold, says it replaces no
    bypass, and is at most 240 characters — the page shows it whole."""
    step = words(language, flow_name, "step", "mode")
    assert step["data"][SWITCH] == label
    help_text = step["data_description"][SWITCH]
    assert 0 < len(help_text) <= 240
    assert "alarm" in help_text.lower()
    assert topic in help_text.lower()
    assert "{" not in help_text


@pytest.mark.parametrize("flow_name", ["config", "options"])
@pytest.mark.parametrize("language", ["en", "pl"])
def test_the_waits_help_says_that_with_everything_shut_it_is_three_minutes_at_most(
    flow_name: str, language: str
) -> None:
    help_text = words(language, flow_name, "step", "mode")["data_description"][WAIT]
    assert 0 < len(help_text) <= 240
    assert "3" in help_text


# --- the notes that say what keeps the alarm from coming (either choice) -----------------------

NOTE_ROOMS, NOTE_HOT_WATER = "guard_note_alarm_rooms", "guard_note_alarm_hot_water"
NOTE_BYPASS, NOTE_NO_PUMP = "guard_note_bypass", "guard_note_no_alarm"


def note_words(key: str) -> str:
    """The English words of a note, as far as they do not hold a room's name."""
    return words("en", "selector", "mode_note", "options", key).split("{")[0].strip()


def said(text: str, key: str) -> bool:
    return note_words(key) in text


async def note_house(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    *,
    hold: bool,
    pump: bool = True,
    hot_water_signal: bool = True,
    dhw: str | None = "combi",
    bypass: bool = False,
    silent_rooms: tuple[str, ...] = (),
    outside: tuple[str, ...] = (),
    decider: bool = True,
) -> None:
    """A house with one room that tells its opening, ``silent_rooms`` that never do, and among them
    those ``outside`` the boiler on purpose; the pump's signal, the hot water's and the boiler's
    kinds as given; the guard's choice ``hold`` stored."""
    from custom_components.vtherm_smart_boiler.core.signals import Signal

    from .harness import BOILER_ENTITIES

    asks_decider(monkeypatch, decider)
    valves(rig)
    entities = {name: rig.zones.add(name, hvac_action="idle") for name in silent_rooms}
    entry_options = with_guard(options(rig.zones), **{SWITCH: hold})
    signals = entry_options["signals"]
    if pump:
        signals[Signal.PUMP_RUNNING.value] = BOILER_ENTITIES[Signal.PUMP_RUNNING]
    if not hot_water_signal:
        signals.pop(Signal.DHW_ACTIVE.value, None)
    boiler = dict(entry_options["boiler"]) | {"bypass": bypass}
    if dhw is None:
        boiler.pop("dhw", None)
    else:
        boiler["dhw"] = dhw
    entry_options["boiler"] = boiler
    if outside:
        entry_options["circuits"] = [
            STRAIGHT_CIRCUIT | {"outside_boiler": [entities[name] for name in outside]}
        ]
    await set_up(rig, add_current_entry(rig, entry_options))


@pytest.mark.parametrize("hold", [False, True], ids=["alarm_only", "hold_and_alarm"])
async def test_a_note_names_every_room_that_never_tells_its_opening(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hold: bool
) -> None:
    """Rooms that never tell how far their valves are open keep the alarm from judging: each is
    named, with either choice; the room that tells is not."""
    await note_house(rig, monkeypatch, hold=hold, silent_rooms=("bath", "hall"))
    text = await notes(rig)
    assert said(text, NOTE_ROOMS)
    for name in ("bath", "hall"):
        assert names_room(text, rig.zones.entities[name], rig.zones.thermostats[name].name), name
    assert not names_room(text, rig.zones.entities["living"], rig.zones.thermostats["living"].name)


@pytest.mark.parametrize("hold", [False, True], ids=["alarm_only", "hold_and_alarm"])
async def test_the_note_names_a_silent_room_outside_the_boiler_too(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hold: bool
) -> None:
    """A room left outside the boiler on purpose does not call it, but it still keeps the alarm
    from judging: it is named all the same (the limit's own notes leave it out)."""
    await note_house(rig, monkeypatch, hold=hold, silent_rooms=("bath", "hall"), outside=("hall",))
    text = await notes(rig)
    assert said(text, NOTE_ROOMS)
    for name in ("bath", "hall"):
        assert names_room(text, rig.zones.entities[name], rig.zones.thermostats[name].name), name


@pytest.mark.parametrize("hold", [False, True], ids=["alarm_only", "hold_and_alarm"])
async def test_no_note_on_rooms_where_every_room_tells(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hold: bool
) -> None:
    await note_house(rig, monkeypatch, hold=hold)
    assert not said(await notes(rig), NOTE_ROOMS)


@pytest.mark.parametrize("hold", [False, True], ids=["alarm_only", "hold_and_alarm"])
@pytest.mark.parametrize(
    ("dhw", "signal", "said_now"),
    [
        ("combi", False, True),  # hot water, no signal
        ("combi", True, False),
        ("none", False, False),  # no hot water: nothing to signal
        (None, False, True),  # not answered: as it has hot water
        (None, True, False),
    ],
    ids=["combi_no_signal", "combi_signal", "none", "unanswered_no_signal", "unanswered_signal"],
)
async def test_a_note_says_the_alarm_needs_the_hot_water_signal_where_there_is_hot_water(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
    hold: bool,
    dhw: str | None,
    signal: bool,
    said_now: bool,
) -> None:
    await note_house(rig, monkeypatch, hold=hold, dhw=dhw, hot_water_signal=signal)
    assert said(await notes(rig), NOTE_HOT_WATER) is said_now


@pytest.mark.parametrize("hold", [False, True], ids=["alarm_only", "hold_and_alarm"])
async def test_a_bypass_gets_its_note_alone_and_none_of_the_alarms(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hold: bool
) -> None:
    """A bypass or a low-loss header needs neither the limit nor the alarm: its note, and not
    the alarm's three — whatever else is missing (no pump signal, a silent room, no hot water
    signal) — with either choice."""
    await note_house(
        rig,
        monkeypatch,
        hold=hold,
        bypass=True,
        pump=False,
        hot_water_signal=False,
        silent_rooms=("bath",),
    )
    text = await notes(rig)
    assert said(text, NOTE_BYPASS)
    for key in (NOTE_ROOMS, NOTE_HOT_WATER, NOTE_NO_PUMP):
        assert not said(text, key), key


@pytest.mark.parametrize("hold", [False, True], ids=["alarm_only", "hold_and_alarm"])
async def test_no_bypass_means_no_bypass_note_and_the_rest_apply(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hold: bool
) -> None:
    await note_house(
        rig, monkeypatch, hold=hold, pump=False, hot_water_signal=False, silent_rooms=("bath",)
    )
    text = await notes(rig)
    assert not said(text, NOTE_BYPASS)
    for key in (NOTE_ROOMS, NOTE_HOT_WATER, NOTE_NO_PUMP):
        assert said(text, key), key


@pytest.mark.parametrize("hold", [False, True], ids=["alarm_only", "hold_and_alarm"])
async def test_a_clean_house_says_none_of_the_alarms_notes(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, hold: bool
) -> None:
    """Pump signal, hot-water signal and every room telling: none of the four."""
    await note_house(rig, monkeypatch, hold=hold)
    text = await notes(rig)
    for key in (NOTE_ROOMS, NOTE_HOT_WATER, NOTE_NO_PUMP, NOTE_BYPASS):
        assert not said(text, key), key


async def test_an_older_vt_gets_no_note_of_the_alarm_with_the_choice_hidden(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Where VT asks no decider and the guard is stored off, the field is hidden and so are its
    notes — whatever is missing."""
    await note_house(
        rig,
        monkeypatch,
        hold=False,
        decider=False,
        pump=False,
        hot_water_signal=False,
        silent_rooms=("bath",),
    )
    names, _values = await fields_and_values(rig)
    assert SWITCH not in names
    text = await notes(rig)
    for key in (NOTE_ROOMS, NOTE_HOT_WATER, NOTE_NO_PUMP, NOTE_BYPASS):
        assert not said(text, key), key
