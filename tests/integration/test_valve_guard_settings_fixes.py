"""W61.13, the fixes after the critique of the settings: the refusal of the switch told apart
before and after Versatile Thermostat hands its rooms over, and a hidden opening time that cannot
be used, put right with the save instead of left to keep the guard out of use.

Written from the plan and the fixes list of the plan's research folder, not from the code. The
settings' other tests are in ``test_valve_guard_settings.py``."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

import pytest
from homeassistant.core import HomeAssistant

from custom_components.vtherm_smart_boiler.vtherm_link import HANDED_OVER_KEY

from . import control_chain
from .guard_support import (
    INVALID_ISSUE,
    OPENING,
    START,
    STOP,
    SWITCH,
    WAIT,
    asks_decider,
    choice,
    fields_of,
    issue,
    running,
    stored,
    try_mode,
)
from .harness import FakeZones
from .test_control import Rig
from .test_control import rig as rig  # the fixture
from .test_outdoor_cutoff_settings import setup_at_mode
from .test_valve_guard_settings import plain_room, relay, valves

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

TEXTS = Path(__file__).parents[2] / "custom_components/vtherm_smart_boiler/translations"

NO_ROOMS_YET = "valve_guard_no_rooms_yet"
NO_OPENING = "valve_guard_no_opening"


def _not_handed_over(hass: HomeAssistant, zones: FakeZones) -> None:
    """VT has handed nothing over in this run: as in a first setup, while VT runs."""
    zones.withdraw()
    hass.data.pop(HANDED_OVER_KEY, None)


# --- the refusal before and after the rooms are handed over, in the settings ----------------------


async def test_the_switch_is_refused_as_no_rooms_yet_before_vt_has_handed_any_room_over(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    plain_room(rig)
    entry = await running(rig)
    before = dict(entry.options)
    _not_handed_over(rig.hass, rig.zones)
    tried = await try_mode(rig, **{SWITCH: True})
    assert not tried.saved
    assert tried.result["errors"] == {SWITCH: NO_ROOMS_YET}
    assert dict(entry.options) == before  # nothing written


async def test_the_switch_is_refused_as_no_opening_once_the_rooms_are_handed_over_and_none_tells(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    plain_room(rig)
    await running(rig)
    assert rig.hass.data.get(HANDED_OVER_KEY) is True
    tried = await try_mode(rig, **{SWITCH: True})
    assert not tried.saved
    assert tried.result["errors"] == {SWITCH: NO_OPENING}


async def test_the_refusal_follows_the_handing_over_both_ways(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Not handed over, then handed over again (VT's reload): each time its own code, and the
    switch is never taken while no room tells."""
    asks_decider(monkeypatch, True)
    plain_room(rig)
    await running(rig)
    rig.hass.data.pop(HANDED_OVER_KEY)
    assert (await try_mode(rig, **{SWITCH: True})).result["errors"] == {SWITCH: NO_ROOMS_YET}
    rig.hass.data[HANDED_OVER_KEY] = True
    assert (await try_mode(rig, **{SWITCH: True})).result["errors"] == {SWITCH: NO_OPENING}
    rig.hass.data.pop(HANDED_OVER_KEY)
    assert (await try_mode(rig, **{SWITCH: True})).result["errors"] == {SWITCH: NO_ROOMS_YET}


@pytest.mark.parametrize("flag", [None, False, "yes", 1, 0, [], {}], ids=repr)
async def test_only_a_clear_true_counts_as_handed_over(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, flag: Any
) -> None:
    """The flag in Home Assistant's data is read strictly: anything but ``True`` is "not yet"."""
    asks_decider(monkeypatch, True)
    plain_room(rig)
    await running(rig)
    if flag is None:
        rig.hass.data.pop(HANDED_OVER_KEY)
    else:
        rig.hass.data[HANDED_OVER_KEY] = flag
    tried = await try_mode(rig, **{SWITCH: True})
    assert not tried.saved
    assert tried.result["errors"] == {SWITCH: NO_ROOMS_YET}


async def test_a_guard_stored_as_on_is_never_refused_before_the_rooms_are_handed_over(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its protection is not taken away: a save with the switch as it is stored is taken."""
    asks_decider(monkeypatch, True)
    plain_room(rig)
    await running(rig, **{SWITCH: True})
    rig.hass.data.pop(HANDED_OVER_KEY)
    tried = await try_mode(rig, **{SWITCH: True})
    assert tried.saved
    assert stored(rig)[SWITCH] is True


async def test_the_switch_off_is_never_refused_before_the_rooms_are_handed_over(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    plain_room(rig)
    await running(rig, **{SWITCH: True})
    rig.hass.data.pop(HANDED_OVER_KEY)
    tried = await try_mode(rig, **{SWITCH: False})
    assert tried.saved
    assert stored(rig)[SWITCH] is False


async def test_the_switch_is_taken_before_the_handing_over_when_the_guard_is_left_off(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No refusal for a guard that stays off, whatever VT has handed over."""
    asks_decider(monkeypatch, True)
    plain_room(rig)
    await running(rig)
    rig.hass.data.pop(HANDED_OVER_KEY)
    tried = await try_mode(rig)
    assert tried.saved
    assert stored(rig).get(SWITCH, False) is False


async def test_where_vt_asks_no_decider_the_switch_is_hidden_handed_over_or_not(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    from .guard_support import abort_open, open_mode

    asks_decider(monkeypatch, False)
    plain_room(rig)
    await running(rig)
    rig.hass.data.pop(HANDED_OVER_KEY)
    form = await open_mode(rig)
    assert SWITCH not in fields_of(form)
    abort_open(rig)


# --- the same in the first setup ------------------------------------------------------------------


async def _at_setup_with_the_switch(
    hass: HomeAssistant, *, answer: bool
) -> tuple[Any, dict[str, Any]]:
    flow_manager = hass.config_entries.flow
    result = await setup_at_mode(hass)
    result = await flow_manager.async_configure(result["flow_id"], {"control_mode": "full"})
    values = control_chain.form_values(result)
    result = await flow_manager.async_configure(
        result["flow_id"], values | {"control_mode": "full", SWITCH: choice(answer)}
    )
    if result["step_id"] != "mode":  # the switch stayed off: nothing more is asked here
        return flow_manager, result
    shown = control_chain.form_values(result)
    result = await flow_manager.async_configure(result["flow_id"], shown | {"control_mode": "full"})
    return flow_manager, result


async def test_at_setup_the_switch_is_refused_as_no_rooms_yet_before_vt_has_handed_any_room_over(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A first installation while VT runs: VT hands its rooms over only once the plugin's entry is
    set up, so the form cannot know one. The message says to finish the setup without the option."""
    asks_decider(monkeypatch, True)
    zones.add("living", hvac_action="idle")
    zones.give_valves("living", 40)
    _not_handed_over(hass, zones)
    flow_manager, result = await _at_setup_with_the_switch(hass, answer=True)
    assert result["step_id"] == "mode"
    assert result["errors"] == {SWITCH: NO_ROOMS_YET}
    flow_manager.async_abort(result["flow_id"])


async def test_at_setup_the_switch_is_refused_as_no_opening_once_handed_over_and_none_tells(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    zones.add("living", hvac_action="idle")  # a plain over_climate
    assert hass.data.get(HANDED_OVER_KEY) is True
    flow_manager, result = await _at_setup_with_the_switch(hass, answer=True)
    assert result["step_id"] == "mode"
    assert result["errors"] == {SWITCH: NO_OPENING}
    flow_manager.async_abort(result["flow_id"])


async def test_at_setup_the_setup_goes_on_without_the_option_where_nothing_is_handed_over(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What the message says to do: finish the setup with the switch off."""
    asks_decider(monkeypatch, True)
    zones.add("living", hvac_action="idle")
    _not_handed_over(hass, zones)
    flow_manager, result = await _at_setup_with_the_switch(hass, answer=False)
    assert not result.get("errors")
    assert result["step_id"] == "name"
    flow_manager.async_abort(result["flow_id"])


# --- while VT reloads -----------------------------------------------------------------------------


async def test_while_vt_reloads_and_holds_no_thermostat_the_refusal_is_no_rooms_yet(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W61.13, the second look: VT had handed its rooms over in this run and now holds none (its
    reload): the run's flag is still true, but no room can be asked. The refusal is "no rooms yet",
    not "no opening"; once VT holds them again and none tells, it is "no opening"."""
    asks_decider(monkeypatch, True)
    plain_room(rig)
    entry = await running(rig)
    assert rig.hass.data.get(HANDED_OVER_KEY) is True
    before = dict(entry.options)
    rig.zones.withdraw()
    assert rig.hass.data.get(HANDED_OVER_KEY) is True  # it had handed some over in this run
    tried = await try_mode(rig, **{SWITCH: True})
    assert not tried.saved
    assert tried.result["errors"] == {SWITCH: NO_ROOMS_YET}
    assert dict(entry.options) == before  # nothing written
    rig.zones.hand_over()
    tried = await try_mode(rig, **{SWITCH: True})
    assert not tried.saved
    assert tried.result["errors"] == {SWITCH: NO_OPENING}


async def test_while_vt_reloads_a_guard_stored_as_on_and_the_switch_off_are_never_refused(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    plain_room(rig)
    await running(rig, **{SWITCH: True})
    rig.zones.withdraw()
    assert (await try_mode(rig, **{SWITCH: True})).saved
    assert (await try_mode(rig, **{SWITCH: False})).saved
    assert stored(rig)[SWITCH] is False


async def test_while_vt_reloads_a_room_that_tells_is_still_no_reason_to_refuse_after_it_is_back(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reload over, a room with valves: the switch is taken as before."""
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig)
    rig.zones.withdraw()
    assert (await try_mode(rig, **{SWITCH: True})).result["errors"] == {SWITCH: NO_ROOMS_YET}
    rig.zones.hand_over()
    assert (await try_mode(rig, **{SWITCH: True})).saved


async def test_at_setup_while_vt_reloads_the_switch_is_refused_as_no_rooms_yet(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The flag of the run is true (VT handed rooms over earlier), yet VT holds none now."""
    asks_decider(monkeypatch, True)
    zones.add("living", hvac_action="idle")
    zones.give_valves("living", 40)
    zones.withdraw()
    assert hass.data.get(HANDED_OVER_KEY) is True
    flow_manager, result = await _at_setup_with_the_switch(hass, answer=True)
    assert result["step_id"] == "mode"
    assert result["errors"] == {SWITCH: NO_ROOMS_YET}
    flow_manager.async_abort(result["flow_id"])


# --- the texts ------------------------------------------------------------------------------------


@pytest.mark.parametrize("language", ["en", "pl"])
@pytest.mark.parametrize("flow_name", ["config", "options"])
def test_the_refusal_for_no_rooms_yet_has_a_text_in_each_flow_and_language(
    language: str, flow_name: str
) -> None:
    errors = json.loads((TEXTS / f"{language}.json").read_text(encoding="utf-8"))[flow_name][
        "error"
    ]
    for code in (NO_ROOMS_YET, NO_OPENING):
        assert errors.get(code, "").strip(), (language, flow_name, code)
    # The two refusals say different things.
    assert errors[NO_ROOMS_YET] != errors[NO_OPENING]
    assert not re.findall(r"{\w+}", errors[NO_ROOMS_YET])  # it takes no placeholder


@pytest.mark.parametrize("flow_name", ["config", "options"])
def test_the_english_text_for_no_rooms_yet_says_to_finish_the_setup_with_alarm_only(
    flow_name: str,
) -> None:
    """The choice is a choice now: the text names the answer to save with (“No, alarm only”, as
    the form words it) and where to choose the hold later (Control mode)."""
    errors = json.loads((TEXTS / "en.json").read_text(encoding="utf-8"))[flow_name]["error"]
    text = errors[NO_ROOMS_YET]
    assert "has not handed its rooms over yet" in text
    assert "Save with “No, alarm only” now" in text  # the choice that holds nothing
    assert "Control mode" in text


@pytest.mark.parametrize("flow_name", ["config", "options"])
def test_the_polish_text_for_no_rooms_yet_names_the_same_answer(flow_name: str) -> None:
    errors = json.loads((TEXTS / "pl.json").read_text(encoding="utf-8"))[flow_name]["error"]
    assert "„Nie, tylko alarm”" in errors[NO_ROOMS_YET]


# --- a hidden opening time that cannot be used ----------------------------------------------------

UNUSABLE = [-1, 11, 1000, "3", "", math.nan, math.inf, True, False, [3], {"a": 1}]


@pytest.mark.parametrize("bad", UNUSABLE, ids=repr)
async def test_a_save_replaces_a_hidden_opening_time_that_cannot_be_used_and_the_notice_goes(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, bad: Any
) -> None:
    """Valves only (no relay): the opening time is not shown, so the form cannot mend it. The
    notice of a value that cannot be used stays up with the guard out of use — the save writes
    the default (3) in its place, and after the reload the notice is gone."""
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig, **{SWITCH: True, OPENING: bad})
    assert issue(rig) is not None  # the notice is up
    tried = await try_mode(rig)
    assert tried.saved
    assert stored(rig)[OPENING] == 3
    assert stored(rig)[SWITCH] is True
    assert issue(rig) is None


@pytest.mark.parametrize("good", [0, 1, 3, 7, 10, 2.5], ids=repr)
async def test_a_hidden_opening_time_that_can_be_used_stays_as_it_is(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, good: float
) -> None:
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig, **{SWITCH: True, OPENING: good})
    assert issue(rig) is None
    tried = await try_mode(rig)
    assert tried.saved
    assert stored(rig)[OPENING] == good
    assert issue(rig) is None


@pytest.mark.parametrize("bad", [-1, 11, "3", math.nan, True], ids=repr)
async def test_the_bad_opening_time_stays_unjudged_where_the_guard_is_off(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, bad: Any
) -> None:
    """Switched off, nothing of the stored numbers is judged or changed."""
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig, **{SWITCH: False, OPENING: bad})
    assert issue(rig) is None
    tried = await try_mode(rig)
    assert tried.saved
    kept = stored(rig)[OPENING]
    assert (kept is bad) or (kept == bad) or (isinstance(bad, float) and math.isnan(kept))
    assert issue(rig) is None


@pytest.mark.parametrize("bad", [-1, 11, "3", math.nan], ids=repr)
async def test_a_bad_hidden_opening_time_is_replaced_when_the_guard_is_switched_on_in_the_form(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, bad: Any
) -> None:
    """Off with a bad value stored, switched on by the save: the value is mended with it, so the
    guard does not start out of use."""
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig, **{SWITCH: False, OPENING: bad})
    tried = await try_mode(rig, **{SWITCH: True})
    assert tried.saved
    assert stored(rig)[SWITCH] is True
    assert stored(rig)[OPENING] == 3
    assert issue(rig) is None


async def test_the_replacement_touches_no_other_number(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    valves(rig)
    await running(rig, **{SWITCH: True, START: 70, STOP: 30, WAIT: 5, OPENING: 11})
    tried = await try_mode(rig)
    assert tried.saved
    held = stored(rig)
    assert (held[START], held[STOP], held[WAIT], held[OPENING]) == (70, 30, 5, 3)


async def test_a_shown_opening_time_is_judged_on_its_field_not_replaced_behind_the_users_back(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Where a room has a relay the opening time is on the form: the form shows the stored value
    and a value outside its box is refused on that field — it is not quietly replaced."""
    asks_decider(monkeypatch, True)
    relay(rig)
    await running(rig, **{SWITCH: True, OPENING: 5})
    tried = await try_mode(rig, **{OPENING: 99})
    assert not tried.saved
    assert OPENING in tried.refused_on
    assert stored(rig)[OPENING] == 5


async def test_the_default_written_over_a_hidden_value_is_not_the_users_number_for_a_relay(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A usable opening time beside a relay stays as set, and a save changes nothing."""
    asks_decider(monkeypatch, True)
    relay(rig)
    await running(rig, **{SWITCH: True, OPENING: 6})
    tried = await try_mode(rig)
    assert tried.saved
    assert stored(rig)[OPENING] == 6
    assert issue(rig) is None


def test_the_notice_of_a_value_that_cannot_be_used_is_the_one_the_tests_read() -> None:
    assert INVALID_ISSUE == "valve_guard_invalid"
