"""W4 (``docs/en/development/plans/plan-w61-enough-flow.md``, R15, "The settings"; the contract
``research/2026-12-31-plan-w61/contract-pause.md``, B): "Least pause after heating" in "Control
mode" — the tick and the length.

Written from the plan and the contract, not from the code. The tick is off by default and shown,
right after the limit of open valves' fields, at the advanced level only, where VT asks a central
boiler decider — or where one is stored as anything but off (then at the simple level too, so that
an older VT put back cannot take the boiler's protection away); hidden, what is stored stays and
is not judged. Switched on, the form shows itself again with the length, from the stored value,
else 5; it takes 3 to 10 minutes in steps of 1, and refuses outside them or no number on the
length's field (``least_pause_out_of_range``), by the one rule the reader of the stored value and
the repair issue use. A form confirmed unchanged writes nothing; the tick off keeps a stored
length and never judges it; "restore advanced defaults" keeps a stored pause.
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
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from custom_components.vtherm_smart_boiler import config_flow as flow
from custom_components.vtherm_smart_boiler.core.least_times import pause_problem

from . import control_chain
from .guard_support import abort_open, asks_decider, fields_of, open_mode, try_mode
from .harness import FakeZones
from .pause_support import (
    DEFAULTS,
    INVALID_ISSUE,
    KEYS,
    MINUTES,
    OUT_OF_RANGE,
    SWITCH,
    issue,
    running,
    stored,
)
from .pause_support import (
    GUARD_SWITCH as GUARD_KEY,
)
from .test_control import (  # the rig fixture comes with them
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


async def fields_and_values(rig: Rig) -> tuple[list[str], dict[str, Any]]:
    form = await open_mode(rig)
    found = (fields_of(form), control_chain.form_values(form))
    abort_open(rig)
    return found


async def selector_config(rig: Rig, key: str) -> dict[str, Any]:
    """The box of one field as the form gives it (its bounds, step and unit)."""
    form = await open_mode(rig)
    try:
        for marker, field in form["data_schema"].schema.items():
            if str(marker) == key:
                return dict(field.config)
    finally:
        abort_open(rig)
    raise AssertionError(f"{key} is not on the form")


# --- shown and hidden ----------------------------------------------------------------------------


@pytest.mark.parametrize("level", ["simple", "advanced"])
async def test_the_tick_is_hidden_where_vt_asks_no_decider(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, level: str
) -> None:
    asks_decider(monkeypatch, False)
    await running(rig, level)
    names, _values = await fields_and_values(rig)
    assert not set(KEYS) & set(names)


async def test_the_tick_is_hidden_at_the_simple_level_though_vt_asks_a_decider(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The plan: advanced. The limit's tick is shown at both levels; the pause's is not."""
    asks_decider(monkeypatch, True)
    await running(rig, "simple")
    names, _values = await fields_and_values(rig)
    assert not set(KEYS) & set(names)
    assert GUARD_KEY in names  # the limit beside it is shown, as before


async def test_the_tick_is_shown_off_at_the_advanced_level_where_vt_asks_a_decider(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "advanced")
    names, values = await fields_and_values(rig)
    assert SWITCH in names
    assert values[SWITCH] is False  # off at first
    assert MINUTES not in names  # the length appears with the tick


async def test_the_tick_comes_right_after_the_limits_fields(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "advanced")
    names, _ = await fields_and_values(rig)
    assert names.index(SWITCH) > names.index("outdoor_cutoff")
    assert names.index(SWITCH) > names.index(GUARD_KEY)
    # Nothing of the others between the limit's switch and the pause's.
    assert names.index(SWITCH) == names.index(GUARD_KEY) + 1


async def test_with_the_limit_on_the_tick_comes_after_its_numbers(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    rig.zones.give_valves("living", [40], kind="over_valve")
    await running(rig, "advanced", **{GUARD_KEY: True})
    names, _ = await fields_and_values(rig)
    assert GUARD_KEY in names
    assert names.index(SWITCH) > names.index("valve_guard_wait_min")


@pytest.mark.parametrize("level", ["simple", "advanced"])
async def test_a_pause_stored_as_on_is_shown_though_vt_asks_no_decider(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, level: str
) -> None:
    """An older VT put back must not take the boiler's protection away: the stored pause shows,
    with its length, at either level, goes on acting and can be switched off."""
    asks_decider(monkeypatch, False)
    await running(rig, level, **{SWITCH: True, MINUTES: 7})
    names, values = await fields_and_values(rig)
    assert {SWITCH, MINUTES} <= set(names)
    assert (values[SWITCH], values[MINUTES]) == (True, 7)


async def test_a_pause_stored_as_on_is_shown_at_the_simple_level_where_vt_asks_a_decider(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "simple", **{SWITCH: True, MINUTES: 4})
    names, values = await fields_and_values(rig)
    assert {SWITCH, MINUTES} <= set(names)
    assert (values[SWITCH], values[MINUTES]) == (True, 4)


async def test_a_pause_stored_as_on_can_be_switched_off_where_vt_asks_no_decider(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, False)
    await running(rig, "simple", **{SWITCH: True, MINUTES: 7})
    tried = await try_mode(rig, **{SWITCH: False})
    assert tried.saved
    assert stored(rig) == {SWITCH: False, MINUTES: 7}  # the length kept, hidden
    names, _ = await fields_and_values(rig)
    assert SWITCH not in names  # off, and VT asks none: hidden again


@pytest.mark.parametrize("level", ["simple", "advanced"])
async def test_a_pause_stored_as_off_is_hidden_where_vt_asks_none(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, level: str
) -> None:
    asks_decider(monkeypatch, False)
    await running(rig, level, **{SWITCH: False, MINUTES: 7})
    names, _ = await fields_and_values(rig)
    assert not set(KEYS) & set(names)


async def test_monitoring_only_hides_it_and_keeps_what_is_stored_unjudged(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No write path, no control mode: nothing to hold. A stored pause — even one that cannot be
    used — stays as it is, is never judged, raises no issue."""
    asks_decider(monkeypatch, True)
    bad = {"control": {SWITCH: True, MINUTES: math.nan}, "level": "advanced"}
    entry = add_current_entry(rig, without_control(options(rig.zones)) | bad)
    await set_up(rig, entry)
    names, _ = await fields_and_values(rig)
    assert not set(KEYS) & set(names)
    tried = await try_mode(rig, control_mode="monitor")
    assert tried.saved
    assert repr(dict(entry.options["control"])) == repr(bad["control"])
    assert issue(rig) is None


async def test_picking_monitoring_only_in_the_form_hides_the_pause_and_refuses_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A pause on, then monitoring only chosen: no control to hold, so the pause is hidden, kept
    as it was and not refused."""
    asks_decider(monkeypatch, True)
    await running(rig, "advanced", **{SWITCH: True, MINUTES: 7})
    tried = await try_mode(rig, control_mode="monitor")
    assert tried.saved
    assert {k: rig.entry.options["control"].get(k) for k in KEYS} == {SWITCH: True, MINUTES: 7}


# --- switching it on ------------------------------------------------------------------------------


async def test_switched_on_it_shows_again_with_the_length_of_five(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "advanced")
    manager = rig.hass.config_entries.options
    form = await open_mode(rig)
    result = await manager.async_configure(
        form["flow_id"], control_chain.form_values(form) | {SWITCH: True}
    )
    assert result["step_id"] == "mode"
    assert not result.get("errors")
    assert {SWITCH, MINUTES} <= set(fields_of(result))
    values = control_chain.form_values(result)
    assert (values[SWITCH], values[MINUTES]) == (True, 5)
    abort_open(rig)


async def test_the_length_is_a_box_of_three_to_ten_minutes_in_steps_of_one(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "advanced", **{SWITCH: True})
    config = await selector_config(rig, MINUTES)
    assert (config["min"], config["max"], config["step"]) == (3, 10, 1)
    assert config.get("unit_of_measurement") == "min"


async def test_switching_on_stores_the_switch_and_five_minutes(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "advanced")
    tried = await try_mode(rig, **{SWITCH: True})
    assert tried.saved
    held = stored(rig)
    assert held[SWITCH] is True
    assert held[MINUTES] == 5
    assert issue(rig) is None


async def test_the_length_picked_is_stored_and_comes_back_on_the_form(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "advanced")
    tried = await try_mode(rig, **{SWITCH: True, MINUTES: 8})
    assert tried.saved
    assert stored(rig) == {SWITCH: True, MINUTES: 8}
    _names, values = await fields_and_values(rig)
    assert (values[SWITCH], values[MINUTES]) == (True, 8)


@pytest.mark.parametrize("minutes", [3, 10])
async def test_a_length_on_a_bound_is_taken_and_stored_as_it_was_given(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, minutes: int
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "advanced")
    tried = await try_mode(rig, **{SWITCH: True, MINUTES: minutes})
    assert tried.saved
    assert stored(rig)[MINUTES] == minutes


async def test_the_pause_and_the_limit_are_saved_together_and_do_not_touch_each_other(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    rig.zones.give_valves("living", [40], kind="over_valve")
    await running(rig, "advanced")
    tried = await try_mode(rig, **{GUARD_KEY: True, SWITCH: True, MINUTES: 6})
    assert tried.saved
    control = rig.entry.options["control"]
    assert control[GUARD_KEY] is True
    assert (control[SWITCH], control[MINUTES]) == (True, 6)
    assert (control["valve_guard_start"], control["valve_guard_stop"]) == (50, 25)


# --- switching it off, and the form saved as it is ------------------------------------------


def but_for_the_mode(entry_options: Mapping[str, Any]) -> dict[str, Any]:
    """The options without the control mode, which the rig's entry, as an older one, does not hold
    and the form writes at its first save."""
    left = copy.deepcopy(dict(entry_options))
    left["boiler"] = {k: v for k, v in left["boiler"].items() if k != "control_mode"}
    return left


async def test_the_form_saved_unchanged_with_the_pause_off_writes_no_key(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "advanced")
    assert stored(rig) == {}
    tried = await try_mode(rig)
    assert tried.saved
    assert stored(rig) == {}  # an "off" where nothing is stored is not written


async def test_the_form_saved_unchanged_with_the_pause_on_changes_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "advanced", **{SWITCH: True, MINUTES: 7})
    before = copy.deepcopy(dict(rig.entry.options))
    tried = await try_mode(rig)
    assert tried.saved
    assert but_for_the_mode(rig.entry.options) == but_for_the_mode(before)


async def test_the_form_saved_unchanged_where_it_is_hidden_changes_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, False)
    await running(rig, "advanced", **{SWITCH: False, MINUTES: 99})
    before = copy.deepcopy(dict(rig.entry.options))
    tried = await try_mode(rig)
    assert tried.saved
    assert but_for_the_mode(rig.entry.options) == but_for_the_mode(before)


async def test_a_simple_level_save_leaves_a_pause_it_does_not_show_as_it_is(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "simple", **{SWITCH: False, MINUTES: 99})
    before = copy.deepcopy(dict(rig.entry.options["control"]))
    tried = await try_mode(rig)
    assert tried.saved
    assert {k: rig.entry.options["control"].get(k) for k in KEYS} == {k: before[k] for k in KEYS}


async def test_switched_off_the_length_stays_stored_and_hidden(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "advanced", **{SWITCH: True, MINUTES: 8})
    tried = await try_mode(rig, **{SWITCH: False})
    assert tried.saved
    assert stored(rig) == {SWITCH: False, MINUTES: 8}
    names, _ = await fields_and_values(rig)
    assert SWITCH in names
    assert MINUTES not in names


async def test_switched_off_a_length_that_cannot_be_used_is_no_refusal(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A stored pause that cannot be used is shown as on; the user switches it off — Home
    Assistant's box wants a length in its bounds in the same answer — and the hidden stored
    length is neither checked nor replaced: it stays, and the issue goes with the save's
    reload."""
    asks_decider(monkeypatch, True)
    await running(rig, "advanced", **{SWITCH: True, MINUTES: 99})
    assert issue(rig) is not None
    tried = await try_mode(rig, **{SWITCH: False, MINUTES: 8})
    assert tried.saved
    assert stored(rig) == {SWITCH: False, MINUTES: 99}
    assert issue(rig) is None


async def test_switched_on_again_it_shows_the_stored_length(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "advanced", **{SWITCH: False, MINUTES: 9})
    form = await open_mode(rig)
    result = await rig.hass.config_entries.options.async_configure(
        form["flow_id"], control_chain.form_values(form) | {SWITCH: True}
    )
    assert control_chain.form_values(result)[MINUTES] == 9
    abort_open(rig)


async def test_switched_on_again_with_a_length_that_cannot_be_used_it_is_judged_once_visible(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "advanced", **{SWITCH: False, MINUTES: 99})
    tried = await try_mode(rig, **{SWITCH: True})
    assert not tried.saved
    assert MINUTES in tried.refused_on
    assert stored(rig) == {SWITCH: False, MINUTES: 99}


# --- refusals -------------------------------------------------------------------------------


@pytest.mark.parametrize("minutes", [2, 2.9, 1, 0, -5, 11, 10.5, 60, 120, 1000])
async def test_a_length_outside_three_to_ten_is_refused_on_its_own_field_and_nothing_is_saved(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, minutes: float
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "advanced")
    tried = await try_mode(rig, **{SWITCH: True, MINUTES: minutes})
    assert not tried.saved
    assert MINUTES in tried.refused_on
    assert stored(rig) == {}


@pytest.mark.parametrize(
    "bad",
    [None, math.nan, math.inf, -math.inf, "x", "", "five", True, False, [5], {"m": 5}],
    ids=repr,
)
async def test_no_number_is_refused_on_the_length_and_nothing_is_saved(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, bad: Any
) -> None:
    """Negative (wrong type, missing, NaN, a flag): Home Assistant's check of the box or the
    form's own refusal — either way on the length, nothing written."""
    asks_decider(monkeypatch, True)
    await running(rig, "advanced")
    tried = await try_mode(rig, **{SWITCH: True, MINUTES: bad})
    assert not tried.saved
    assert MINUTES in tried.refused_on
    assert stored(rig) == {}


async def test_a_refusal_leaves_the_stored_pause_as_it_was(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "advanced", **{SWITCH: True, MINUTES: 6})
    tried = await try_mode(rig, **{MINUTES: 11})
    assert not tried.saved
    assert stored(rig) == {SWITCH: True, MINUTES: 6}


async def test_a_length_stored_out_of_range_is_shown_and_refused_until_it_is_fixed(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks_decider(monkeypatch, True)
    await running(rig, "advanced", **{SWITCH: True, MINUTES: 11})
    assert issue(rig) is not None
    names, values = await fields_and_values(rig)
    assert MINUTES in names
    assert values[MINUTES] == 11  # what is stored, so that the user sees what is wrong
    tried = await try_mode(rig)
    assert not tried.saved
    assert MINUTES in tried.refused_on
    tried = await try_mode(rig, **{MINUTES: 10})
    assert tried.saved
    assert stored(rig) == {SWITCH: True, MINUTES: 10}
    assert issue(rig) is None


@pytest.mark.parametrize("minutes", [2, 2.5, 3, 3.5, 5, 9.99, 10, 10.01, 11, 1e-9, 1e9])
async def test_the_form_refuses_what_the_shared_rule_finds_and_nothing_else(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, minutes: float
) -> None:
    """One rule, shared with the reader of the stored value: where the form takes a length, the
    rule finds no fault in it; where the form refuses, the rule does (the form's box may refuse
    what is off its step, never take what the rule refuses)."""
    asks_decider(monkeypatch, True)
    await running(rig, "advanced")
    tried = await try_mode(rig, **{SWITCH: True, MINUTES: minutes})
    if pause_problem(minutes):
        assert not tried.saved
        assert MINUTES in tried.refused_on
    elif tried.saved:
        assert pause_problem(stored(rig)[MINUTES]) is False
        assert issue(rig) is None


async def test_a_refusal_has_a_text_whose_placeholders_the_form_fills(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A clear message: the refusal's code has a text in both languages, in the options' flow and
    the setup's, and every ``{name}`` in it is a description placeholder "Control mode" gives —
    the bounds, 3 and 10 minutes."""
    asks_decider(monkeypatch, True)
    await running(rig, "advanced", **{SWITCH: True})
    form = await open_mode(rig)
    given = form.get("description_placeholders") or {}
    abort_open(rig)
    assert {"pause_min", "pause_max"} <= set(given)
    assert "3" in str(given["pause_min"])
    assert "10" in str(given["pause_max"])
    for language in ("en", "pl"):
        texts = json.loads((TEXTS / f"{language}.json").read_text(encoding="utf-8"))
        for where in ("options", "config"):
            text = texts[where]["error"][OUT_OF_RANGE]
            assert text.strip(), (language, where)
            assert set(re.findall(r"{(\w+)}", text)) == {"pause_min", "pause_max"}, (
                language,
                where,
            )
            assert text.format(**given).count("{") == 0


# --- hand-made stored values ---------------------------------------------------------------------

BAD_SWITCHES: list[Any] = ["yes", "true", "on", "", 1, 0, 2, [True], {"on": True}, math.nan]
BAD_MINUTES: list[Any] = [
    "5",
    "five",
    "",
    [5],
    {"m": 5},
    True,
    math.nan,
    math.inf,
    -math.inf,
    float("1e400"),
    10**400,  # a whole number too large for a float, as a hand-made store may hold it
    2,
    11,
    0,
    -3,
    99,
]


def _id(value: Any) -> str:
    return f"{type(value).__name__}-{str(value)[:10]}".replace(" ", "_")


@pytest.mark.parametrize("bad", BAD_SWITCHES, ids=_id)
@pytest.mark.parametrize("level", ["simple", "advanced"])
async def test_a_switch_that_is_no_yes_or_no_never_stops_the_form_or_the_setup(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, bad: Any, level: str
) -> None:
    """Negative (wrong type, NaN, swapped for a number): the entry loads, the repair issue is
    raised, the form opens — the stored switch shown so that it can be mended — and a save writes
    a real yes or no and takes the issue away."""
    asks_decider(monkeypatch, True)
    entry = await running(rig, level, **{SWITCH: bad})
    assert entry.state is ConfigEntryState.LOADED
    assert issue(rig) is not None
    names, _values = await fields_and_values(rig)
    assert SWITCH in names
    tried = await try_mode(rig)
    assert tried.saved
    assert isinstance(stored(rig)[SWITCH], bool)
    assert issue(rig) is None


@pytest.mark.parametrize("bad", BAD_MINUTES, ids=_id)
async def test_minutes_that_cannot_be_used_never_stop_the_form_or_the_setup(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, bad: Any
) -> None:
    """Negative (wrong type, NaN, ±infinity, 2 and 11): the entry loads, the issue is raised, the
    form opens with a finite length in its box; a save either refuses it on the length or writes
    a length the rule takes — never a crash, never the value that cannot be used."""
    asks_decider(monkeypatch, True)
    entry = await running(rig, "advanced", **{SWITCH: True, MINUTES: bad})
    assert entry.state is ConfigEntryState.LOADED
    assert issue(rig) is not None
    names, values = await fields_and_values(rig)
    assert {SWITCH, MINUTES} <= set(names)
    assert isinstance(values[MINUTES], int | float)
    assert not isinstance(values[MINUTES], bool)
    assert math.isfinite(values[MINUTES])
    tried = await try_mode(rig)
    if tried.saved:
        assert pause_problem(stored(rig)[MINUTES]) is False
        assert issue(rig) is None
    else:
        assert MINUTES in tried.refused_on
        assert issue(rig) is not None


@pytest.mark.parametrize("bad", [None, 1e400, "x", math.nan, [3]], ids=_id)
async def test_a_tick_stored_as_off_hides_its_length_and_never_judges_it(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, bad: Any
) -> None:
    asks_decider(monkeypatch, True)
    entry = await running(rig, "advanced", **{SWITCH: False, MINUTES: bad})
    assert entry.state is ConfigEntryState.LOADED
    assert issue(rig) is None
    tried = await try_mode(rig)
    assert tried.saved
    assert repr(stored(rig)[MINUTES]) == repr(bad)


# --- restore advanced defaults, the rows -----------------------------------------------------


def test_the_pause_is_kept_by_restore_advanced_defaults() -> None:
    assert not set(KEYS) & set(flow.CONTROL_ADVANCED_KEYS)
    stored_options = {"control": {SWITCH: True, MINUTES: 7, "off_setpoint": 12.0}}
    flow.restore_advanced_defaults(stored_options)
    assert stored_options["control"] == {SWITCH: True, MINUTES: 7}


def test_the_settings_rows_know_every_new_field() -> None:
    """The page's settings, the journal of changes and the state lines read ``SETTINGS``."""
    rows = {s.field: s for s in flow.SETTINGS}
    for key in KEYS:
        row = rows[f"control.{key}"]
        assert (row.group, row.step) == ("mode", "mode"), key
        assert row.entity is False
    assert rows[f"control.{SWITCH}"].default is DEFAULTS[SWITCH]
    assert rows[f"control.{MINUTES}"].default == DEFAULTS[MINUTES]
    assert rows[f"control.{MINUTES}"].unit == "min"


def test_the_repair_issue_is_named_in_both_languages() -> None:
    """The issue's texts, with the placeholders the plugin gives it: the stored switch and the
    stored minutes."""
    for language in ("en", "pl"):
        texts = json.loads((TEXTS / f"{language}.json").read_text(encoding="utf-8"))["issues"]
        text = texts[INVALID_ISSUE]
        assert text["title"].strip()
        assert text["description"].strip()
        assert "{" not in text["title"]
        assert set(re.findall(r"{(\w+)}", text["description"])) == {"switch", "minutes"}


# --- the setup ------------------------------------------------------------------------------------


async def setup_mode_form(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch, *, asks: bool
) -> dict[str, Any]:
    """The setup at "Control mode" with a control mode picked."""
    asks_decider(monkeypatch, asks)
    zones.add("living", hvac_action="idle")
    zones.give_valves("living", 40)
    result = await setup_at_mode(hass)
    assert SWITCH not in fields_of(result)  # before a control mode is picked: none
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"control_mode": "full"}
    )


async def test_at_setup_a_mode_that_is_taken_writes_no_pause_and_the_form_does_not_break(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The level of detail is asked after this step, so the advanced tick is not there yet (the
    plan: advanced only), the limit's is; what the form shows is taken as it is, nothing of the
    pause is stored, and the setup goes on."""
    flow_manager = hass.config_entries.flow
    result = await setup_mode_form(hass, zones, monkeypatch, asks=True)
    assert result["step_id"] == "mode"
    assert not result.get("errors")
    assert not set(KEYS) & set(fields_of(result))
    shown = control_chain.form_values(result)
    assert GUARD_KEY in shown  # the limit's tick is the plan's, at both levels
    result = await flow_manager.async_configure(result["flow_id"], shown | {"control_mode": "full"})
    assert result["step_id"] == "name"
    flow_manager.async_abort(result["flow_id"])


async def test_at_setup_the_tick_is_hidden_where_vt_asks_no_decider(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    flow_manager = hass.config_entries.flow
    result = await setup_mode_form(hass, zones, monkeypatch, asks=False)
    assert not set(KEYS) & set(fields_of(result))
    result = await flow_manager.async_configure(
        result["flow_id"], control_chain.form_values(result) | {"control_mode": "full"}
    )
    assert result["step_id"] == "name"
    flow_manager.async_abort(result["flow_id"])
