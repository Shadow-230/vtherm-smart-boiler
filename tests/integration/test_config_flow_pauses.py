"""W64.3 (``docs/en/development/plans/plan-w64-boiler-pause.md``, "The switch, the texts, the
tools"): the switch "Count the boiler's own pauses" in the settings — shown where it can work,
saved on and off, a stored value that is no yes or no shown to be fixed (as the bypass), options
from before the update read as off."""

# The config-flow tests' ``entities`` fixture is imported by name: a test's parameter of that name
# is the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import copy
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.vtherm_smart_boiler import config_flow as flow
from custom_components.vtherm_smart_boiler.config import EntryConfig

from .test_config_flow import (
    _mocked_integrations_stop_unloaded,  # noqa: F401  (autouse: the flow tests' own teardown)
    create_entry,
    entities,  # noqa: F401
    options_step,
    panel_set,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

FIELD = "count_pauses"
SIGNALS_NEEDED = {
    "flame": "binary_sensor.flame",
    "pump_running": "binary_sensor.pump",
    "dhw_active": "binary_sensor.hot_water",
}


def ready(**change: Any) -> dict[str, Any]:
    """Options where the switch can work: the advanced level, control set up, the flame, the
    pump and the hot-water signal picked. ``change`` replaces whole sections; ``None`` drops
    one."""
    options: dict[str, Any] = {
        "level": "advanced",
        "control": {"write_path": "opentherm_gw"},
        "signals": dict(SIGNALS_NEEDED),
    }
    for key, value in change.items():
        if value is None:
            options.pop(key, None)
        else:
            options[key] = value
    return options


def asked(options: dict[str, Any]) -> set[str]:
    return panel_set(options, flow.HEATING)


def test_the_switch_is_shown_where_it_can_work() -> None:
    """W64.3: advanced level, control set up, the flame and Pump running picked, and the
    hot-water signal picked: it is asked in Heating."""
    assert FIELD in asked(ready())


def test_the_switch_is_shown_for_a_boiler_that_heats_no_hot_water_without_its_signal() -> None:
    """W64.3: a boiler type that heats no hot water needs no hot-water signal."""
    signals = {k: v for k, v in SIGNALS_NEEDED.items() if k != "dhw_active"}
    options = ready(signals=signals, boiler={"type": "single"})
    assert FIELD in asked(options)


@pytest.mark.parametrize("kind", ["single_tank", "combi", "combi_tank"])
def test_the_switch_needs_the_hot_water_signal_where_the_boiler_may_heat_hot_water(
    kind: str,
) -> None:
    """R1: hot water must be known off; where the boiler may heat it and no signal says when,
    the switch is not shown."""
    signals = {k: v for k, v in SIGNALS_NEEDED.items() if k != "dhw_active"}
    assert FIELD not in asked(ready(signals=signals, boiler={"type": kind}))
    assert FIELD in asked(ready(boiler={"type": kind}))


@pytest.mark.parametrize("missing", ["flame", "pump_running", "dhw_active"])
def test_the_switch_is_hidden_with_each_of_its_signals_missing_in_turn(missing: str) -> None:
    """W64.3: without the flame, without Pump running, without the hot-water signal (on a boiler
    whose type is not known to heat none): hidden."""
    signals = {k: v for k, v in SIGNALS_NEEDED.items() if k != missing}
    assert FIELD not in asked(ready(signals=signals))


@pytest.mark.parametrize("empty", ["", None])
def test_a_signal_stored_empty_is_a_missing_signal(empty: str | None) -> None:
    """Wrong input: a signal stored as an empty text or ``None`` is not picked."""
    for key in SIGNALS_NEEDED:
        signals = SIGNALS_NEEDED | {key: empty}
        assert FIELD not in asked(ready(signals=signals)), key


@pytest.mark.parametrize(
    "control",
    [None, {}, {"write_path": ""}, {"write_path": None}, "opentherm_gw", ["relay"]],
    ids=["absent", "empty", "blank_path", "no_path", "text", "list"],
)
def test_the_switch_is_hidden_without_control_set_up(control: Any) -> None:
    """W64.3: the sensor exists only where control is set up; without it, or with a control
    section that names no write path or is no mapping, the switch is hidden."""
    assert FIELD not in asked(ready(control=control))


def test_the_switch_is_hidden_at_the_simple_level() -> None:
    """W64.3: an advanced setting."""
    assert FIELD not in asked(ready(level="simple"))


@pytest.mark.parametrize("level", [None, "", "expert", 3])
def test_a_level_that_is_not_advanced_hides_the_switch(level: Any) -> None:
    options = ready()
    options["level"] = level
    assert FIELD not in asked(options)


def test_a_stored_on_stays_shown_to_be_turned_off() -> None:
    """W64.3: a stored "on" stays shown — at the simple level, without the signals — so it can
    be turned off."""
    on = {"boiler": {FIELD: True}}
    assert FIELD in asked({"level": "advanced"} | on)
    assert FIELD in asked(ready(signals={}, boiler={FIELD: True}))
    assert FIELD in asked(ready(control=None, boiler={FIELD: True}))


def test_a_stored_off_is_not_shown_where_the_switch_cannot_work() -> None:
    assert FIELD not in asked({"level": "simple", "boiler": {FIELD: False}})
    assert FIELD not in asked(ready(signals={}, boiler={FIELD: False}))


@pytest.mark.parametrize("stored", [1, 0, "yes", "on", "true", "false", [True], 2.5])
def test_a_stored_value_that_is_no_yes_or_no_is_shown_to_be_fixed(stored: Any) -> None:
    """As the bypass: a value the options cannot take is shown, whatever the level, with no
    signals, and the save refuses it with the field's name, on the Heating panel."""
    options: dict[str, Any] = {"level": "simple", "boiler": {FIELD: stored}}
    assert FIELD in asked(options)
    assert flow.validate_problem(options) == ("invalid_boiler", FIELD)
    assert flow.problem_step("invalid_boiler", FIELD) == "heating"


def test_a_stored_yes_or_no_is_no_problem() -> None:
    for stored in (True, False):
        options = ready(boiler={FIELD: stored})
        assert flow.validate_problem(options) is None


def test_the_switch_is_saved_on_and_off() -> None:
    """W64.3: the answer is stored in the boiler's section and read by the installation."""
    options = ready()
    flow.apply_panel(options, flow.HEATING, {FIELD: True} | SIGNALS_NEEDED)
    assert options["boiler"][FIELD] is True
    assert EntryConfig.from_options(options).installation.boiler.count_pauses is True
    flow.apply_panel(options, flow.HEATING, {FIELD: False} | SIGNALS_NEEDED)
    assert options["boiler"][FIELD] is False
    assert EntryConfig.from_options(options).installation.boiler.count_pauses is False


def test_a_save_that_does_not_answer_the_switch_keeps_what_is_stored() -> None:
    """A form without the answer (the field left out) changes no stored value."""
    options = ready(boiler={FIELD: True})
    flow.apply_panel(options, flow.HEATING, SIGNALS_NEEDED)
    assert options["boiler"][FIELD] is True


def test_a_hidden_switch_keeps_its_stored_value_at_the_save() -> None:
    """A3: a field hidden is kept, not dropped nor set by an answer given to a form that did not
    ask it. The pump's signal gone, an "on" is shown (to be turned off) — and a "False"
    answered to a hidden one changes nothing."""
    options = ready(signals={"flame": "binary_sensor.flame"}, boiler={FIELD: False})
    assert FIELD not in asked(options)
    flow.apply_panel(options, flow.HEATING, {FIELD: True, "flame": "binary_sensor.flame"})
    assert options["boiler"].get(FIELD, False) is False


def test_the_default_is_off() -> None:
    """The cautious default: the field is asked off where nothing is stored."""
    options = ready()
    schema = flow.panel_schema(options, flow.HEATING)
    markers = {str(marker): marker for marker in schema.schema}
    assert FIELD in markers
    assert markers[FIELD].default() is False
    on = ready(boiler={FIELD: True})
    markers = {str(marker): marker for marker in flow.panel_schema(on, flow.HEATING).schema}
    assert markers[FIELD].default() is True


def test_options_from_before_the_update_read_as_off_and_are_no_problem() -> None:
    """No migration: an entry whose boiler section never held the field reads off."""
    options = ready(boiler={"type": "combi", "bypass": True})
    assert EntryConfig.from_options(options).installation.boiler.count_pauses is False
    assert flow.validate_problem(options) is None
    before = copy.deepcopy(options)
    assert FIELD in asked(options)
    assert options == before  # asking changes nothing


def test_the_switch_is_a_setting_of_the_heating_panel_and_a_hidden_one_at_the_simple_level() -> (
    None
):
    """The simple level counts a stored "on" as a hidden advanced setting (it differs from the
    default), so that "restore defaults" is offered; a stored "off" is no hidden setting."""
    on = {"level": "simple", "boiler": {FIELD: True}}
    off = {"level": "simple", "boiler": {FIELD: False}}
    assert flow.has_hidden_advanced(on)
    assert not flow.has_hidden_advanced(off)


# --- "Restore advanced settings to their defaults" (W64.3) -------------------------------------


def test_restoring_the_advanced_defaults_switches_the_counting_off_and_keeps_the_facts() -> None:
    """W64.3: the switch is a choice, not a fact of the boiler: restore drops it, while the
    bypass, the modulation's meaning and the rest of the boiler section stay."""
    options: dict[str, Any] = {
        "level": "simple",
        "boiler": {
            FIELD: True,
            "bypass": True,
            "modulation_scale": "capacity",
            "type": "combi",
            "condensing": False,
            "anti_cycling_min": 7.0,
        },
    }
    flow.restore_advanced_defaults(options)
    assert options["boiler"].get(FIELD, False) is False
    assert options["boiler"]["bypass"] is True
    assert options["boiler"]["modulation_scale"] == "capacity"
    assert options["boiler"]["type"] == "combi"
    assert options["boiler"]["condensing"] is False
    assert options["boiler"]["anti_cycling_min"] == 7.0
    assert (
        EntryConfig.from_options(
            options | {"signals": SIGNALS_NEEDED}
        ).installation.boiler.count_pauses
        is False
    )


def test_restoring_the_defaults_where_the_switch_is_already_off_changes_nothing_of_it() -> None:
    off = {"boiler": {FIELD: False, "bypass": True}}
    gone = {"boiler": {"bypass": True}}
    for options in (off, gone):
        flow.restore_advanced_defaults(options)
        assert options["boiler"].get(FIELD, False) is False
        assert options["boiler"]["bypass"] is True


def test_restoring_with_no_boiler_section_or_an_unreadable_one_does_not_fail() -> None:
    """Missing and wrong input: no boiler section, ``None``, or text — no crash."""
    for options in ({}, {"boiler": None}, {"boiler": "unreadable"}, {"boiler": []}):
        flow.restore_advanced_defaults(options)


async def test_going_to_the_simple_level_with_restore_drops_the_switch_and_without_keeps_it(
    hass: HomeAssistant, entities: dict[str, str]
) -> None:
    """The settings' flow: "Restore advanced settings to their defaults" ticked, on going to the
    simple level, drops the switch and keeps the bypass and the modulation scale; unticked, the
    switch stays on."""
    entry_id = await create_entry(hass, entities, "advanced")
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            "boiler": {**entry.options["boiler"], FIELD: True, "bypass": True},
        },
    )
    await hass.async_block_till_done()

    async def switch(restore: bool) -> None:
        result = await hass.config_entries.options.async_init(entry_id)
        next_step = "level_hidden" if "level_hidden" in result["menu_options"] else "level"
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"next_step_id": next_step}
        )
        result = await options_step(hass, result, {"level": "simple", "restore_defaults": restore})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()

    await switch(restore=False)
    stored = hass.config_entries.async_get_entry(entry_id).options
    assert stored["level"] == "simple"
    assert stored["boiler"][FIELD] is True  # unticked: it stays on
    await switch(restore=True)
    stored = hass.config_entries.async_get_entry(entry_id).options
    assert stored["boiler"].get(FIELD, False) is False
    assert stored["boiler"]["bypass"] is True
    assert stored["boiler"]["modulation_scale"] == "capacity"
