"""W33 (``docs/en/development/plans/plan-w33-outdoor-cutoff.md``, R1, W33-D2, W33-D11): the outdoor
cut-off's settings — three fields in "Control mode", at both levels, hidden in monitoring only.

The switch is on by default with 20 °C and a band of 1 K; the temperature and the band are
revealed while it is on ("A2") and kept, hidden, while it is off. The form refuses a threshold
outside 10–30 °C, a band outside 0.5–3 K and a return point (threshold − band) below 9 °C, with a
tolerance for the rounding of a °F answer; a value off the 0.5 step is accepted. It never refuses
for a missing outdoor source. Temperatures are in the unit of Home Assistant, stored in °C and K.
The VTherm Dashboard's settings show the same form; the Boiler page's own form keeps the stored
cut-off; "restore defaults" never resets it; a save that changes it keeps control (I23.5).
"""

# The control tests' ``rig`` and the config flow tests' ``entities`` fixtures are imported by
# name: each test's parameter of that name is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
import logging
import math
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.config_flow import (
    CONTROL_ADVANCED_KEYS,
    apply_cutoff,
    restore_advanced_defaults,
)
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.control_config import WritePath, fixed_keys

from . import control_chain
from .carry_run_support import (
    ROUTES,
    assert_taken_up_cleanly,
    heating,
    last_setpoint,
    route_ids,
)
from .cutoff_support import (
    BAND,
    BINARY_SENSOR,
    DEFAULTS,
    HINT_PLACEHOLDER,
    KEYS,
    SWITCH,
    TEMPERATURE,
    cutoff_issues,
    with_cutoff,
)
from .test_acceptance import Rig as SimRig
from .test_acceptance import rig as sim_rig  # noqa: F401
from .test_carry_lapse import TAKEN_UP
from .test_config_flow import (
    controlled_options,
    entities,  # noqa: F401
    page_save,
    step,
)
from .test_control import (  # the rig fixture comes with them
    START,
    Rig,
    add_current_entry,
    options,
    rig,  # noqa: F401
    seed_main,
    set_up,
    without_control,
)
from .test_outdoor_cutoff_stored import warm
from .test_settings_ws import answers, controlled_entry, item_of, read, save, settings_client

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DAY_S = 86400.0


def fields_of(result: dict[str, Any]) -> set[str]:
    return {str(marker) for marker in result["data_schema"].schema}


async def open_mode(rig: Rig) -> dict[str, Any]:
    assert rig.entry is not None
    manager = rig.hass.config_entries.options
    menu = await manager.async_init(rig.entry.entry_id)
    result = await manager.async_configure(menu["flow_id"], {"next_step_id": "mode"})
    assert result["step_id"] == "mode"
    return result


async def submit(rig: Rig, **answered: Any) -> dict[str, Any]:
    """ "Control mode" answered with what it shows and ``answered`` — each field only once the form
    shows it, as a user fills in the fields a first answer reveals (A2) — and the result of the
    last round: the menu where the form took it, else the form that refuses."""
    manager = rig.hass.config_entries.options
    result = await open_mode(rig)
    for _ in range(4):
        asked = fields_of(result)
        sent = control_chain.form_values(result) | {
            key: value for key, value in answered.items() if key in asked
        }
        result = await manager.async_configure(result["flow_id"], sent)
        if (
            result["type"] is not FlowResultType.FORM
            or result.get("errors")
            or fields_of(result) == asked
        ):
            break
    return result


def abort_open(rig: Rig) -> None:
    manager = rig.hass.config_entries.options
    for flow in manager.async_progress():
        manager.async_abort(flow["flow_id"])


async def try_save(rig: Rig, **answered: Any) -> tuple[bool, dict[str, Any]]:
    """Whether the form took ``answered`` and "Save and finish" stored it; a refusal — the form's
    own error, or Home Assistant's check of the field — leaves nothing open."""
    assert rig.entry is not None
    manager = rig.hass.config_entries.options
    try:
        result = await submit(rig, **answered)
    except InvalidData:
        abort_open(rig)
        return False, {}
    if result["type"] is not FlowResultType.MENU:
        abort_open(rig)
        return False, result
    done = await manager.async_configure(result["flow_id"], {"next_step_id": "save"})
    assert done["type"] is FlowResultType.CREATE_ENTRY, done
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    return True, done


def stored(rig: Rig) -> dict[str, Any]:
    """The three keys as the stored options give them (R1): a key missing, or none, reads as
    its default — a save that leaves a default unchanged does not write it."""
    assert rig.entry is not None
    control = rig.entry.options["control"]
    return {key: DEFAULTS[key] if control.get(key) is None else control[key] for key in KEYS}


async def running(rig: Rig, **cutoff: Any) -> MockConfigEntry:
    entry = add_current_entry(rig, with_cutoff(options(rig.zones), **cutoff))
    await set_up(rig, entry)
    return entry


# --- what the form shows ----------------------------------------------------------------------


@pytest.mark.parametrize("level", ["simple", "advanced"])
async def test_the_form_shows_the_switch_on_with_20_and_1_at_both_levels(
    rig: Rig, level: str
) -> None:
    """ "Control mode" at both levels of detail: the switch on by default, the temperature 20 °C
    and the band 1 K revealed."""
    entry_options = options(rig.zones) | {"level": level}
    await set_up(rig, add_current_entry(rig, entry_options))
    form = await open_mode(rig)
    assert {SWITCH, TEMPERATURE, BAND} <= fields_of(form)
    values = control_chain.form_values(form)
    assert (values[SWITCH], values[TEMPERATURE], values[BAND]) == (True, 20.0, 1.0)
    abort_open(rig)


async def test_the_form_shows_the_stored_values(rig: Rig) -> None:
    await running(rig, **{SWITCH: True, TEMPERATURE: 24.5, BAND: 2.5})
    values = control_chain.form_values(await open_mode(rig))
    assert (values[SWITCH], values[TEMPERATURE], values[BAND]) == (True, 24.5, 2.5)
    abort_open(rig)


async def test_in_fahrenheit_the_form_shows_68_and_a_band_of_2(rig: Rig) -> None:
    """I14.13: temperatures in °F where Home Assistant uses °F, the band as a difference in °F —
    shown on the whole-degree step the plugin gives a 0.5 K step in °F, as for its other
    differences: 1 K shows as 2 °F."""
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    await set_up(rig, add_current_entry(rig, options(rig.zones)))
    values = control_chain.form_values(await open_mode(rig))
    assert values[TEMPERATURE] == pytest.approx(68.0, abs=0.01)
    assert values[BAND] == pytest.approx(2.0, abs=0.01)
    abort_open(rig)


async def test_in_fahrenheit_the_answers_are_stored_in_celsius_and_kelvin(rig: Rig) -> None:
    """The form saved as shown (68 °F, 2 °F) keeps 20.0 °C and 1.0 K; 68 °F with 1.8 °F is
    20.0 °C and 1.0 K; 75 °F with 2.7 °F is 23.89 °C and 1.5 K, rounded to two decimals."""
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    await set_up(rig, add_current_entry(rig, options(rig.zones)))
    taken, _ = await try_save(rig)
    assert taken
    assert stored(rig) == {SWITCH: True, TEMPERATURE: 20.0, BAND: 1.0}
    taken, _ = await try_save(rig, **{TEMPERATURE: 68, BAND: 1.8})
    assert taken
    assert stored(rig)[TEMPERATURE] == pytest.approx(20.0, abs=0.005)
    assert stored(rig)[BAND] == pytest.approx(1.0, abs=0.005)
    assert stored(rig)[SWITCH] is True
    taken, _ = await try_save(rig, **{TEMPERATURE: 75, BAND: 2.7})
    assert taken
    assert stored(rig)[TEMPERATURE] == pytest.approx(23.89, abs=0.005)
    assert stored(rig)[BAND] == pytest.approx(1.5, abs=0.005)


# --- the bounds, the floor ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "taken"),
    [
        (9.5, False),
        (30.5, False),
        (10.0, True),
        (30.0, True),
        (22.5, True),
        (-5.0, False),
        (1000.0, False),
        ("warm", False),
        (math.nan, False),
        (math.inf, False),
    ],
    ids=repr,
)
async def test_the_threshold_is_bounded_to_10_30(rig: Rig, value: Any, taken: bool) -> None:
    """9.5 and 30.5 are refused, 10 and 30 taken; text and NaN are refused, nothing saved."""
    await running(rig)
    before = copy.deepcopy(dict(rig.entry.options))
    ok, result = await try_save(rig, **{TEMPERATURE: value})
    assert ok is taken
    if taken:
        assert stored(rig)[TEMPERATURE] == value
    else:
        assert dict(rig.entry.options) == before
        if result:  # the form's own refusal names the field
            assert TEMPERATURE in result["errors"]
        assert not rig.hass.config_entries.options.async_progress()


@pytest.mark.parametrize(
    ("value", "taken"),
    [
        (0.4, False),
        (3.1, False),
        (0.5, True),
        (3.0, True),
        (0.0, False),
        (-1.0, False),
        ("one", False),
        (math.nan, False),
        (math.inf, False),
    ],
    ids=repr,
)
async def test_the_band_is_bounded_to_half_a_kelvin_to_3(rig: Rig, value: Any, taken: bool) -> None:
    await running(rig)
    before = copy.deepcopy(dict(rig.entry.options))
    ok, result = await try_save(rig, **{BAND: value})
    assert ok is taken
    if taken:
        assert stored(rig)[BAND] == value
    else:
        assert dict(rig.entry.options) == before
        if result:
            assert BAND in result["errors"]


@pytest.mark.parametrize(
    ("temperature", "band", "taken"),
    [
        (10.0, 1.5, False),  # heating would return at 8.5, under the 9 °C floor
        (10.0, 1.0, True),  # returns at 9.0
        (11.0, 2.0, True),
        (10.0, 3.0, False),
        (12.0, 3.0, True),  # at exactly 9.0
        (10.5, 1.5, True),
        (10.49, 1.5, True),  # 8.99: inside the tolerance of two roundings
        (10.495, 1.5, True),  # 8.995: 0.005 under
        (10.48, 1.5, False),  # 8.98: 0.02 under
        (20.3, 1.2, True),  # off the 0.5 step: accepted
    ],
    ids=repr,
)
async def test_the_return_point_may_not_fall_below_9_celsius(
    rig: Rig, temperature: float, band: float, taken: bool
) -> None:
    await running(rig)
    before = copy.deepcopy(dict(rig.entry.options))
    ok, result = await try_save(rig, **{TEMPERATURE: temperature, BAND: band})
    assert ok is taken
    if taken:
        # read back on the plugin's two stored decimals (10.495 may come back as 10.49)
        assert stored(rig)[TEMPERATURE] == pytest.approx(temperature, abs=0.005)
        assert stored(rig)[BAND] == pytest.approx(band, abs=0.005)
        assert cutoff_issues(rig.hass, rig.entry) == {}
    else:
        assert dict(rig.entry.options) == before
        assert result["step_id"] == "mode"
        assert result["errors"]  # a field's error, in the form


async def test_the_floor_in_fahrenheit_accepts_51_with_2_8_and_refuses_50_with_2_8(
    rig: Rig,
) -> None:
    """51 °F is 10.56 °C and 2.8 °F is 1.56 K: 9.00 °C after rounding to two decimals — taken,
    stored, and unusable at no later setup (control runs, the cut-off on, no repair issue). 50 °F
    with 2.8 °F is 10.00 °C − 1.56 K = 8.44 °C: refused, the error naming the floor, 48.2 °F."""
    rig.hass.config.units = US_CUSTOMARY_SYSTEM
    warm(rig, outdoor=35.0)
    entry = await running(rig)
    ok, _ = await try_save(rig, **{TEMPERATURE: 51, BAND: 2.8})
    assert ok
    assert stored(rig)[TEMPERATURE] == pytest.approx(10.56, abs=0.005)
    assert stored(rig)[BAND] == pytest.approx(1.56, abs=0.005)
    await rig.hass.async_block_till_done(wait_background_tasks=True)
    assert cutoff_issues(rig.hass, entry) == {}  # not unusable at the setup the save caused
    await rig.switch(True)
    await rig.advance(60)
    assert rig.state("sensor", "control_state").attributes["outdoor_cutoff"] == "holding"
    before = copy.deepcopy(dict(entry.options))
    ok, result = await try_save(rig, **{TEMPERATURE: 50, BAND: 2.8})
    assert not ok
    assert result["errors"]
    assert "48.2" in str(result["description_placeholders"])
    assert dict(entry.options) == before


# --- the switch ----------------------------------------------------------------------------


async def test_the_switch_off_keeps_the_hidden_threshold_and_band_as_stored(rig: Rig) -> None:
    """Saved with the switch off: the threshold and band unchanged, no refusal from the hidden
    fields."""
    await running(rig, **{TEMPERATURE: 25.0, BAND: 2.0})
    ok, _ = await try_save(rig, **{SWITCH: False})
    assert ok
    assert stored(rig) == {SWITCH: False, TEMPERATURE: 25.0, BAND: 2.0}
    form = await open_mode(rig)
    assert not {TEMPERATURE, BAND} & fields_of(form)  # hidden while it is off
    assert control_chain.form_values(form)[SWITCH] is False
    abort_open(rig)


async def test_a_stored_pair_past_the_floor_hidden_behind_the_switch_off_is_no_refusal(
    rig: Rig,
) -> None:
    await running(rig, **{SWITCH: False, TEMPERATURE: 10.0, BAND: 3.0})
    ok, _ = await try_save(rig)  # as the form shows it: the pair hidden
    assert ok
    assert stored(rig) == {SWITCH: False, TEMPERATURE: 10.0, BAND: 3.0}


async def test_switching_back_on_reveals_the_stored_values_then_refuses_a_bad_pair(
    rig: Rig,
) -> None:
    """The switch on again: the form is shown once more ("A2") with the stored threshold and
    band; the pair behind it past the floor is then refused — checked once visible."""
    await running(rig, **{SWITCH: False, TEMPERATURE: 25.0, BAND: 2.0})
    manager = rig.hass.config_entries.options
    form = await open_mode(rig)
    result = await manager.async_configure(
        form["flow_id"], control_chain.form_values(form) | {SWITCH: True}
    )
    assert result["step_id"] == "mode"
    assert not result.get("errors")
    values = control_chain.form_values(result)
    assert (values[TEMPERATURE], values[BAND]) == (25.0, 2.0)
    abort_open(rig)
    ok, result = await try_save(rig, **{SWITCH: True, TEMPERATURE: 10.0, BAND: 3.0})
    assert not ok
    assert stored(rig) == {SWITCH: False, TEMPERATURE: 25.0, BAND: 2.0}


# --- no refusal for a missing source; the hint ---------------------------------------------


async def test_a_missing_outdoor_source_refuses_nothing_and_the_cutoff_never_holds(
    rig: Rig,
) -> None:
    """W33-D11: no outdoor sensor and no weather entity picked: the form takes the switch on and
    saves; the status is ``no_live_reading`` and heating follows VT."""
    entry_options = options(rig.zones)
    entry_options["signals"] = {k: v for k, v in entry_options["signals"].items() if k != "outdoor"}
    await set_up(rig, add_current_entry(rig, entry_options))
    ok, _ = await try_save(rig, **{SWITCH: True, TEMPERATURE: 22.0, BAND: 1.5})
    assert ok
    assert stored(rig) == {SWITCH: True, TEMPERATURE: 22.0, BAND: 1.5}
    await rig.switch(True)
    await rig.advance(60)
    state = rig.state("sensor", "control_state")
    assert state.attributes["outdoor_cutoff"] == "no_live_reading"
    assert ("ch", True) in rig.gateway.calls
    assert ("ch", False) not in rig.gateway.calls


def measured(value: float) -> dict[str, float]:
    return {"value": value, "confidence": 0.6, "at": START.timestamp() - DAY_S}


@pytest.mark.parametrize(
    ("heating_threshold", "cutoff", "band", "shown"),
    [
        (15.0, 20.0, 1.0, True),  # below threshold − band = 19
        (19.0, 20.0, 1.0, False),  # equal to it: the cut-off shapes those days
        (22.0, 20.0, 1.0, False),  # above it
        (None, 20.0, 1.0, False),  # nothing measured
        (15.0, 17.0, 1.0, True),  # the hint follows the stored cut-off: 16
        (16.0, 17.0, 1.0, False),
    ],
)
async def test_the_hint_shows_a_measured_threshold_only_below_the_return_point(
    rig: Rig, heating_threshold: float | None, cutoff: float, band: float, shown: bool
) -> None:
    """W33-D2: the monitor's measured heating threshold is a hint in the form's description,
    never applied — shown only where it lies below threshold − band."""
    entry = add_current_entry(
        rig, with_cutoff(options(rig.zones), **{TEMPERATURE: cutoff, BAND: band})
    )
    if heating_threshold is not None:
        seed_main(rig.storage, entry, measured={"heating_threshold": measured(heating_threshold)})
    await set_up(rig, entry)
    form = await open_mode(rig)
    hint = form["description_placeholders"].get(HINT_PLACEHOLDER, "")
    if shown:
        assert str(int(heating_threshold or 0)) in hint
    else:
        assert hint == ""
    abort_open(rig)
    assert stored(rig)[TEMPERATURE] == cutoff  # shown, never applied


@pytest.mark.parametrize(
    ("heating_threshold", "stored_pair", "shown"),
    [
        # 10 - 3 = 7 is below the 9 °C floor: unusable. The defaults' return point, 19, applies,
        # not the stored pair's own, 7.
        (15.0, (10.0, 3.0), True),
        (18.9, (10.0, 3.0), True),
        (19.0, (10.0, 3.0), False),
        (22.0, (10.0, 3.0), False),
        # A threshold out of 10-30 °C: its own return point, 34, would show a 25; the defaults' 19
        # does not.
        (25.0, (35.0, 1.0), False),
        (15.0, (35.0, 1.0), True),
        # A band out of 0.5-3 K: its own return point, 24.8, would show a 21; the defaults' does
        # not.
        (21.0, (25.0, 0.2), False),
        (15.0, (25.0, 0.2), True),
    ],
)
async def test_an_unusable_stored_pair_gives_the_hint_the_defaults_return_point(
    rig: Rig, heating_threshold: float, stored_pair: tuple[float, float], shown: bool
) -> None:
    """W33-D13, W33-D2: where the stored threshold and band cannot be used, the cut-off runs on
    the defaults (20 °C, 1 K), so the hint's return point is 19 °C, whatever the stored pair
    would give. The form opens and the unusable pair is left as stored."""
    cutoff = {TEMPERATURE: stored_pair[0], BAND: stored_pair[1]}
    entry = add_current_entry(rig, with_cutoff(options(rig.zones), **cutoff))
    seed_main(rig.storage, entry, measured={"heating_threshold": measured(heating_threshold)})
    await set_up(rig, entry)
    form = await open_mode(rig)
    hint = form["description_placeholders"].get(HINT_PLACEHOLDER, "")
    if shown:
        assert str(int(heating_threshold)) in hint
    else:
        assert hint == ""
    abort_open(rig)
    assert stored(rig) == {SWITCH: True, **cutoff}


async def test_without_the_hint_text_in_the_translations_the_form_opens_with_no_hint(
    rig: Rig,
) -> None:
    """W33-D2: where Home Assistant has no text for the hint, the form still opens (no error, no
    waiting note) with an empty hint rather than a blank line or a raw key."""
    entry = add_current_entry(rig, options(rig.zones))
    seed_main(rig.storage, entry, measured={"heating_threshold": measured(15.0)})
    await set_up(rig, entry)
    with patch(
        "custom_components.vtherm_smart_boiler.config_flow.async_get_translations",
        AsyncMock(return_value={}),
    ) as translations:
        form = await open_mode(rig)
    translations.assert_awaited()
    assert form["step_id"] == "mode"
    assert not form.get("errors")
    placeholders = form["description_placeholders"]
    assert placeholders[HINT_PLACEHOLDER] == ""
    assert placeholders["waits"] == ""
    assert {SWITCH, TEMPERATURE, BAND} <= fields_of(form)
    abort_open(rig)


# --- apply_cutoff on its own ---------------------------------------------------------------


def _control_options(**control: Any) -> dict[str, Any]:
    return {"control": {"write_path": "opentherm_gw", **control}}


def test_apply_cutoff_keeps_a_stored_threshold_and_band_the_answers_leave_out() -> None:
    """R1: with the switch answered on and no threshold or band in the answers, the stored ones
    stay as they are: nothing is written for what was not asked."""
    stored_options = _control_options(**{SWITCH: True, TEMPERATURE: 25.0, BAND: 2.0})
    before = copy.deepcopy(stored_options)
    apply_cutoff(stored_options, {SWITCH: True})
    assert stored_options == before


def test_apply_cutoff_with_the_switch_on_and_nothing_stored_writes_nothing() -> None:
    """R1: the switch is on by default; answered on, with no threshold or band asked and none
    stored, the options are as they were: no key is written."""
    stored_options = _control_options()
    before = copy.deepcopy(stored_options)
    apply_cutoff(stored_options, {SWITCH: True})
    assert stored_options == before
    assert not set(KEYS) & set(stored_options["control"])


def test_apply_cutoff_changes_the_switch_alone_and_keeps_the_stored_numbers() -> None:
    """Where the answer differs: only the switch is written; the stored threshold and band stay."""
    stored_options = _control_options(**{SWITCH: True, TEMPERATURE: 25.0, BAND: 2.0})
    apply_cutoff(stored_options, {SWITCH: False})
    assert stored_options["control"][SWITCH] is False
    assert stored_options["control"][TEMPERATURE] == 25.0
    assert stored_options["control"][BAND] == 2.0


# --- monitoring only -----------------------------------------------------------------------


async def test_monitoring_only_shows_no_field_and_keeps_stored_values_unused(rig: Rig) -> None:
    """R4: the fields hidden in monitoring only; a stored value stays as it was after a save, no
    binary sensor, no issue."""
    bad = {SWITCH: True, TEMPERATURE: 25.0, BAND: 2.0}
    entry = add_current_entry(rig, without_control(options(rig.zones)) | {"control": bad})
    await set_up(rig, entry)
    form = await open_mode(rig)
    assert not set(KEYS) & fields_of(form)
    abort_open(rig)
    # The form asks the mode, with no stored answer to show (the entry never chose one): the
    # user keeps monitoring only.
    ok, _ = await try_save(rig, control_mode="monitor")
    assert ok
    assert entry.options["boiler"].get("control_mode") in (None, "monitor")
    assert dict(entry.options["control"]) == bad
    assert cutoff_issues(rig.hass, entry) == {}
    from homeassistant.helpers import entity_registry as er

    registry = er.async_get(rig.hass)
    assert (
        registry.async_get_entity_id("binary_sensor", DOMAIN, f"{entry.entry_id}_{BINARY_SENSOR}")
        is None
    )


# --- "restore defaults", the carry ---------------------------------------------------------------


def test_restore_defaults_at_simple_keeps_the_three_keys() -> None:
    """The cut-off is not an advanced key: "restore defaults" never resets it."""
    assert not set(KEYS) & set(CONTROL_ADVANCED_KEYS)
    stored_options = {
        "control": {
            SWITCH: False,
            TEMPERATURE: 25.0,
            BAND: 2.0,
            "off_setpoint": 12.0,
            "ramp_k_per_min": 1.0,
        }
    }
    restore_advanced_defaults(stored_options)
    assert stored_options["control"] == {SWITCH: False, TEMPERATURE: 25.0, BAND: 2.0}


@pytest.mark.parametrize("owed", [False, True])
@pytest.mark.parametrize("path", list(WritePath))
def test_the_cutoff_is_not_among_what_a_save_compares_for_a_hand_back(
    path: WritePath, owed: bool
) -> None:
    """I23.5: a save that changes only the cut-off hands nothing back — its keys are not among
    those that cannot change while control holds the boiler, nor among those a hand-back is
    judged by."""
    assert not set(KEYS) & set(fixed_keys(path, owed=owed))


@pytest.mark.parametrize(
    "change",
    [{TEMPERATURE: 25.0}, {BAND: 2.0}, {SWITCH: False}],
    ids=["threshold", "band", "switch"],
)
@pytest.mark.parametrize("route", ROUTES, ids=route_ids())
async def test_a_save_that_changes_the_cutoff_keeps_control(
    sim_rig: SimRig, caplog: pytest.LogCaptureFixture, route: Any, change: dict[str, Any]
) -> None:
    """I23.5: control heats through a lapsing setpoint (a gateway, EMS-ESP) and the cut-off's
    threshold, band or switch is saved: the settings save reloads, but the control section the
    carry compares is unchanged for it — the last command is given again, no hand-back, no new
    session, and control holds the boiler throughout."""
    rig = sim_rig
    caplog.set_level(logging.INFO, logger="custom_components.vtherm_smart_boiler.control")
    await heating(rig, route)
    before = last_setpoint(route.log(rig))
    written = len(route.log(rig))
    assert rig.entry is not None
    changed = with_cutoff(copy.deepcopy(dict(rig.entry.options)), **change)
    rig.hass.config_entries.async_update_entry(rig.entry, options=changed)
    await rig.hass.async_block_till_done()
    await rig.advance(60)
    tail = route.log(rig)[written:]
    assert ("setpoint", 0.0) not in tail  # no hand-back
    assert ("setpoint", route.whole_hand_back()[0][1]) not in tail
    assert ("setpoint", before) in tail  # the last command given again
    assert TAKEN_UP in caplog.text  # the carry was taken up, not given up
    assert rig.sim.plant.override_active(rig.now())
    assert_taken_up_cleanly(rig)


# --- the setup ------------------------------------------------------------------------------------


async def setup_at_mode(hass: HomeAssistant) -> dict[str, Any]:
    flow = hass.config_entries.flow
    result = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["step_id"] == "connection"
    answer = {"connection": "other_entity", "heat_source": "gas", "type": "single"}
    result = await step(hass, result, answer | {"technology": "condensing"})
    assert result["step_id"] == "mode"
    return result


async def test_at_setup_the_mode_picks_the_cutoff_fields_in_the_same_form(
    hass: HomeAssistant,
) -> None:
    """A2 at setup: before a mode is chosen the cut-off's fields are not there; a control mode
    shows the form again with the switch on, 20 °C and 1 K; no source is asked yet ("Heating"
    comes after) and nothing is refused for it; the hint is empty — there is no monitor yet."""
    flow = hass.config_entries.flow
    result = await setup_at_mode(hass)
    assert not set(KEYS) & fields_of(result)
    result = await flow.async_configure(result["flow_id"], {"control_mode": "full"})
    assert result["step_id"] == "mode"
    assert not result.get("errors")
    assert set(KEYS) <= fields_of(result)
    values = control_chain.form_values(result)
    assert (values[SWITCH], values[TEMPERATURE], values[BAND]) == (True, 20.0, 1.0)
    assert result["description_placeholders"].get(HINT_PLACEHOLDER, "") == ""
    result = await flow.async_configure(result["flow_id"], values | {"control_mode": "full"})
    assert result["step_id"] == "name"  # taken, with no outdoor source picked
    hass.config_entries.flow.async_abort(result["flow_id"])


@pytest.mark.parametrize(
    ("temperature", "band"), [(10.0, 1.5), (9.5, 1.0), (20.0, 3.5), (31.0, 1.0), (20.0, 0.4)]
)
async def test_at_setup_a_bad_value_is_refused_in_the_same_form(
    hass: HomeAssistant, temperature: float, band: float
) -> None:
    flow = hass.config_entries.flow
    result = await setup_at_mode(hass)
    result = await flow.async_configure(result["flow_id"], {"control_mode": "full"})
    values = control_chain.form_values(result)
    try:
        result = await flow.async_configure(
            result["flow_id"], values | {TEMPERATURE: temperature, BAND: band}
        )
    except InvalidData:
        return  # Home Assistant's own check of the field's box
    assert result["step_id"] == "mode"
    assert result["errors"]
    flow.async_abort(result["flow_id"])


async def test_at_setup_going_back_to_monitoring_only_hides_the_fields_and_refuses_nothing(
    hass: HomeAssistant,
) -> None:
    """A control mode shown the fields, then monitoring only chosen — with a pair past the floor
    left in them: nothing is refused, the setup goes on."""
    flow = hass.config_entries.flow
    result = await setup_at_mode(hass)
    result = await flow.async_configure(result["flow_id"], {"control_mode": "full"})
    values = control_chain.form_values(result)
    result = await flow.async_configure(
        result["flow_id"], values | {"control_mode": "monitor", TEMPERATURE: 10.0, BAND: 3.0}
    )
    assert not result.get("errors")
    assert result["step_id"] == "name"
    flow.async_abort(result["flow_id"])


# --- the VTherm Dashboard's settings and the Boiler page ----------------------------------------


async def test_the_dashboard_settings_show_the_three_fields(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    controlled_entry(hass, entities)
    client = await settings_client(hass, hass_ws_client)
    mode = item_of(await read(client, language="en"), "mode")["forms"][0]
    names = {field["name"] for field in mode["fields"]}
    assert set(KEYS) <= names
    assert (mode["values"][SWITCH], mode["values"][TEMPERATURE], mode["values"][BAND]) == (
        True,
        20.0,
        1.0,
    )
    for name in KEYS:
        field = next(f for f in mode["fields"] if f["name"] == name)
        assert field["label"], name
        assert field["helper"], name


async def test_the_dashboard_saves_a_valid_value_and_a_refused_band_saves_nothing(
    hass: HomeAssistant, hass_ws_client: Any, entities: dict[str, str]
) -> None:
    entry = controlled_entry(hass, entities)
    before = copy.deepcopy(dict(entry.options))
    client = await settings_client(hass, hass_ws_client)
    mode = item_of(await read(client, language="en"), "mode")["forms"][0]

    # Threshold 10 with a band of 1.5 returns at 8.5: past the 9 °C floor.
    edit = {"mode": {"mode": answers(mode, **{TEMPERATURE: 10.0, BAND: 1.5})}}
    result = await save(client, language="en", sections=edit)
    assert result["saved"] is False
    stop = result["stop"]
    assert (stop["kind"], stop["item"]) == ("errors", "mode")
    assert stop["form"]["errors"]
    assert dict(entry.options) == before
    assert not hass.config_entries.options.async_progress()

    edit = {"mode": {"mode": answers(mode, **{TEMPERATURE: 22.0, BAND: 1.5})}}
    result = await save(client, language="en", sections=edit)
    assert result == {"saved": True}
    await hass.async_block_till_done()
    assert (entry.options["control"][TEMPERATURE], entry.options["control"][BAND]) == (22.0, 1.5)


async def test_the_boiler_pages_own_form_keeps_the_stored_cutoff(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The page's save opens the flow at its own form, which asks no cut-off field: what is
    stored stays."""
    keys = {SWITCH: False, TEMPERATURE: 25.0, BAND: 2.0}
    options_ = with_cutoff(controlled_options(entities), **keys)
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options_)
    entry.add_to_hass(hass)
    await page_save(hass, entry.entry_id, {})
    assert {k: entry.options["control"].get(k) for k in KEYS} == keys
