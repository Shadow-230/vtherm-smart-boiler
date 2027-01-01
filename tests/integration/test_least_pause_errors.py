"""W4 (``plan-w61-enough-flow.md``, "The least pause", settings): the form's check of the pause's
length, ``pause_errors``, on its own. Written from the plan, not from the code.

The settings flow itself is in ``test_least_pause_settings.py`` (the refusals of 2, 11, no number
and NaN on the field, nothing saved, in the settings and at setup); there Home Assistant's number
box turns most wrong lengths away before the form's own check sees them. The form's check is the
second line, the one the stored value's reader shares (``pause_problem``): a length outside 3 to 10
minutes, or no finite number, is refused on its own field, where the pause is asked for and
switched on; hidden or switched off, what is stored stays and is never judged.
"""

from __future__ import annotations

import math
from typing import Any

import pytest

from custom_components.vtherm_smart_boiler import config_flow as flow

SWITCH = flow.LEAST_PAUSE
MINUTES = flow.LEAST_PAUSE_MIN
ADVANCED = {flow.LEVEL: flow.LEVEL_ADVANCED}
FULL = {flow.BOILER: {flow.CONTROL_MODE: flow.ControlMode.FULL.value}}
OFFERED = flow.GuardView(offered=True)
NOT_OFFERED = flow.GuardView(offered=False)
REFUSED = {MINUTES: flow.PAUSE_ERROR}


def house(**kw: Any) -> dict[str, Any]:
    """Options of an advanced house with control, as the flow reads them."""
    return {**ADVANCED, **FULL, **kw}


# --- the length, refused --------------------------------------------------------------------


@pytest.mark.parametrize("minutes", [2, 2.9, 1, 0, -5, 11, 10.5, 60, 1000])
def test_a_length_outside_three_to_ten_is_refused_on_its_own_field(minutes: float) -> None:
    assert flow.pause_errors(house(), {SWITCH: True, MINUTES: minutes}, OFFERED) == REFUSED


@pytest.mark.parametrize(
    "bad",
    [None, math.nan, math.inf, -math.inf, "x", "", "five", True, False, [5], {"m": 5}, 10**400],
    ids=repr,
)
def test_no_number_is_refused_on_the_field(bad: Any) -> None:
    """Negative: wrong type, missing, NaN, a flag, a whole number no float can hold."""
    assert flow.pause_errors(house(), {SWITCH: True, MINUTES: bad}, OFFERED) == REFUSED


def test_no_length_in_the_answers_at_all_is_refused() -> None:
    assert flow.pause_errors(house(), {SWITCH: True}, OFFERED) == REFUSED


@pytest.mark.parametrize("minutes", [3, 3.0, 4, 5.5, 10, 10.0])
def test_a_length_from_three_to_ten_is_no_error(minutes: float) -> None:
    assert flow.pause_errors(house(), {SWITCH: True, MINUTES: minutes}, OFFERED) == {}


# --- where it is not asked -------------------------------------------------------------------


@pytest.mark.parametrize("switch", [False, None, "yes", 1, 0])
def test_a_pause_not_switched_on_is_never_refused(switch: Any) -> None:
    """Only a plain yes asks for the pause: off, missing or no yes or no judges no length."""
    assert flow.pause_errors(house(), {SWITCH: switch, MINUTES: 2}, OFFERED) == {}


def test_a_pause_left_out_of_the_answers_is_never_refused() -> None:
    assert flow.pause_errors(house(), {MINUTES: 2}, OFFERED) == {}


def test_a_pause_not_shown_is_never_refused() -> None:
    """Not offered (VT asks no decider) and nothing stored: the field is not in the form, so
    what the answers carry is not judged."""
    assert flow.pause_errors(house(), {SWITCH: True, MINUTES: 2}, NOT_OFFERED) == {}


def test_a_pause_not_shown_at_the_simple_level_is_never_refused() -> None:
    options = {**FULL, flow.LEVEL: flow.LEVEL_SIMPLE}
    assert flow.pause_errors(options, {SWITCH: True, MINUTES: 2}, OFFERED) == {}


def test_a_house_without_control_shows_no_pause_and_refuses_nothing() -> None:
    options = {
        **ADVANCED,
        flow.BOILER: {flow.CONTROL_MODE: flow.ControlMode.MONITOR.value},
    }
    assert flow.pause_errors(options, {SWITCH: True, MINUTES: 2}, OFFERED) == {}


def test_a_stored_pause_shows_the_field_though_vt_asks_no_decider_and_refuses_a_bad_length() -> (
    None
):
    """One stored as on must be shown, to be switched off or mended, whatever VT is now."""
    options = house(**{flow.CONTROL: {SWITCH: True, MINUTES: 6}})
    assert flow.pause_errors(options, {SWITCH: True, MINUTES: 2}, NOT_OFFERED) == REFUSED
    assert flow.pause_errors(options, {SWITCH: True, MINUTES: 6}, NOT_OFFERED) == {}


def test_a_stored_pause_stays_unjudged_where_the_form_hides_it() -> None:
    """Hidden, what is stored stays, neither read nor judged: VT asks no decider and it is
    stored off."""
    options = house(**{flow.CONTROL: {SWITCH: False, MINUTES: 99}})
    assert flow.pause_errors(options, {SWITCH: True, MINUTES: 99}, NOT_OFFERED) == {}


def test_options_without_a_control_section_or_of_the_wrong_kind_raise_nothing() -> None:
    for junk in (None, "x", 5, [1]):
        options = house(**{flow.CONTROL: junk})
        assert flow.pause_errors(options, {SWITCH: True, MINUTES: 2}, OFFERED) == REFUSED
