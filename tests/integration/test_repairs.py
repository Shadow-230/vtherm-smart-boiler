"""The repair flows: settling an owed hand-back by hand (S-45), and every other issue."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.components.repairs import ConfirmRepairFlow
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.repairs import (
    ReloadVtFlow,
    ReturnedByHandFlow,
    async_create_fix_flow,
    async_release,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def test_only_an_owed_hand_back_with_its_entry_gets_the_release_flow(
    hass: HomeAssistant,
) -> None:
    """Any other issue, or one whose entry is not named, gets Home Assistant's plain
    confirmation: nothing is released by it."""
    owed = await async_create_fix_flow(hass, "hand_back_owed_abc", {"entry_id": "abc"})
    assert isinstance(owed, ReturnedByHandFlow)
    for issue_id, data in (
        ("auto_tpi_blocked_abc", {"entry_id": "abc"}),
        ("hand_back_owed_abc", None),
        ("hand_back_owed_abc", {"entry_id": 5}),
    ):
        assert isinstance(await async_create_fix_flow(hass, issue_id, data), ConfirmRepairFlow)


async def test_reload_vt_once_closes_only_once_a_thermostat_has_come(
    hass: HomeAssistant,
) -> None:
    """I12.11 (gap 18): the first installation's "reload VT once" — its form says how; its
    "done" checks again, and the issue closes only once VT has handed a thermostat over: before,
    the form stays with what is missing."""
    from custom_components.vtherm_smart_boiler.vtherm_link import register_thermostat

    flow = await async_create_fix_flow(hass, "vt_reload_once_abc", {"entry_id": "abc"})
    assert isinstance(flow, ReloadVtFlow)
    flow.hass = hass
    shown = await flow.async_step_init()
    assert (shown["type"], shown["step_id"], shown["errors"]) == ("form", "done", {})
    refused = await flow.async_step_done({})
    assert refused["type"] == "form"
    assert refused["errors"] == {"base": "no_thermostats_yet"}
    register_thermostat(hass, object())  # VT reloaded: a thermostat handed over
    done = await flow.async_step_done({})
    assert done["type"] == "create_entry"


async def test_releasing_an_entry_that_is_gone_changes_nothing(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    await async_release(hass, "no_such_entry")
    assert not [key for key in hass_storage if key.startswith(DOMAIN)]


async def test_a_release_by_hand_without_an_entry_store_writes_the_control_store_only(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """S-45 with the entry not loaded and its main store lost: the control store says nothing
    is owed any more, and no main store is made up."""
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", options={})
    entry.add_to_hass(hass)
    key = f"{DOMAIN}.{entry.entry_id}.control"
    hass_storage[key] = {
        "version": 1,
        "key": key,
        "data": {"controlling": True, "hand_back_pending": True},
    }
    await async_release(hass, entry.entry_id)
    await hass.async_block_till_done()
    assert hass_storage[key]["data"]["controlling"] is False
    assert hass_storage[key]["data"]["hand_back_pending"] is False
    assert f"{DOMAIN}.{entry.entry_id}" not in hass_storage


@pytest.mark.parametrize(
    ("state", "locked", "busy"),
    [
        ("setup_in_progress", False, True),
        ("unload_in_progress", False, True),
        ("not_loaded", True, True),  # between a reload's unload and its setup
        ("not_loaded", False, False),
    ],
)
async def test_a_release_confirmed_while_the_entry_is_busy_is_refused(
    hass: HomeAssistant, hass_storage: dict[str, Any], state: str, locked: bool, busy: bool
) -> None:
    """PB-56: a release confirmed while the entry is set up, unloaded or reloaded wrote the
    stores directly, then the entry's own save overwrote them and the debt came back. The flow
    is aborted then, asking to retry, and nothing is written; an idle entry (negative) is
    released as before."""
    from homeassistant.config_entries import ConfigEntryState

    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", options={})
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState(state))
    key = f"{DOMAIN}.{entry.entry_id}.control"
    owed = {"controlling": True, "hand_back_pending": True}
    hass_storage[key] = {"version": 1, "key": key, "data": dict(owed)}
    flow = ReturnedByHandFlow(entry.entry_id)
    flow.hass = hass
    if locked:
        await entry.setup_lock.acquire()
    try:
        result = await flow.async_step_confirm({})
    finally:
        if locked:
            entry.setup_lock.release()
    await hass.async_block_till_done()
    if busy:
        assert result["type"] == "abort"
        assert result["reason"] == "entry_busy"
        assert hass_storage[key]["data"] == owed
    else:
        assert result["type"] == "create_entry"
        assert hass_storage[key]["data"]["hand_back_pending"] is False


async def test_a_changed_default_is_kept_or_replaced_by_the_new_one(hass: HomeAssistant) -> None:
    """The owner's decision of 2026-11-30: a flue-gas warning the user chose is reviewed — a
    fixable warning issue with two choices. "Keep my value" records it as kept for good, and the
    issue does not come back; "use the new default" drops it so 90 °C applies."""
    from homeassistant.helpers import issue_registry as ir

    from custom_components.vtherm_smart_boiler import _report_changed_defaults
    from custom_components.vtherm_smart_boiler.changed_defaults import migrate
    from custom_components.vtherm_smart_boiler.repairs import ChangedDefaultFlow

    registry = ir.async_get(hass)
    for answer, expected in (
        ("keep", {"flue_gas_warning": 95.0, "flue_gas_alarm": 110.0}),
        ("use_default", {"flue_gas_alarm": 110.0}),
    ):
        monitor = {"flue_gas_warning": 95.0, "flue_gas_alarm": 110.0}
        options = migrate({"signals": {"flue_gas": "sensor.flue"}, "monitor": monitor})
        entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
        entry.add_to_hass(hass)
        _report_changed_defaults(hass, entry)
        issue_id = f"changed_default_flue_gas_warning_{entry.entry_id}"
        issue = registry.async_get_issue(DOMAIN, issue_id)
        assert issue is not None
        assert (issue.is_fixable, issue.severity) == (True, ir.IssueSeverity.WARNING)
        assert issue.translation_key == "changed_default_flue_gas_warning"
        assert issue.data == {"entry_id": entry.entry_id, "review": "flue_gas_warning"}
        flow = await async_create_fix_flow(hass, issue_id, issue.data)
        assert isinstance(flow, ChangedDefaultFlow)
        flow.hass = hass
        menu = await flow.async_step_init()
        assert (menu["type"], menu["menu_options"]) == ("menu", ["keep", "use_default"])
        shown = menu["description_placeholders"]
        assert (shown["value"], shown["old"], shown["new"]) == ("95 °C", "85 °C", "90 °C")
        step = flow.async_step_keep if answer == "keep" else flow.async_step_use_default
        assert (await step())["type"] == "create_entry"
        assert entry.options["monitor"] == expected
        _report_changed_defaults(hass, entry)  # the setup after the answer
        assert registry.async_get_issue(DOMAIN, issue_id) is None
    kept = hass.config_entries.async_entries(DOMAIN)[0]
    assert kept.options["reviews"] == {"flue_gas_warning": {"value": 95.0, "kept": True}}


async def test_a_new_default_that_does_not_fit_or_a_lost_entry_changes_nothing(
    hass: HomeAssistant,
) -> None:
    """A flue-gas alarm limit not above 90 °C: "use the new default" is refused, the options
    unchanged; an entry that is gone, or a review this version does not know, aborts; an issue
    without its review gets the plain confirmation."""
    from custom_components.vtherm_smart_boiler.changed_defaults import migrate
    from custom_components.vtherm_smart_boiler.repairs import ChangedDefaultFlow

    options = migrate(
        {
            "signals": {"flue_gas": "sensor.flue"},
            "monitor": {"flue_gas_warning": 85.0, "flue_gas_alarm": 88.0},
        }
    )
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    flow = ChangedDefaultFlow(entry.entry_id, "flue_gas_warning")
    flow.hass = hass
    refused = await flow.async_step_use_default()
    assert (refused["type"], refused["reason"]) == ("abort", "default_does_not_fit")
    assert entry.options == options
    for entry_id, key in (("missing", "flue_gas_warning"), (entry.entry_id, "unknown")):
        lost = ChangedDefaultFlow(entry_id, key)
        lost.hass = hass
        for step in (lost.async_step_init, lost.async_step_keep):
            aborted = await step()
            assert (aborted["type"], aborted["reason"]) == ("abort", "not_running")
    plain = await async_create_fix_flow(hass, "changed_default_x_abc", {"entry_id": "abc"})
    assert isinstance(plain, ConfirmRepairFlow)


# --- The boiler's technology for an entry stored as "not condensing" (the owner's decision of
# 2026-11-30) ------------------------------------------------------------------------------------

NOT_CONDENSING_ENTRY = {
    "signals": {"flame": "binary_sensor.flame", "flow": "sensor.flow"},
    "boiler": {"class": "flow_setpoint", "condensing": False, "heat_source": "gas"},
    "control": {
        "write_path": "opentherm_gw",
        "gateway_id": "gw",
        "confirmed_entity": "sensor.setpoint",
        "topology": "gateway_with_thermostat",
        "thermostat_kind": "opentherm",
        "curve": {"slope": 1.2},
        "hard_min": 25.0,
    },
}


async def test_an_entry_stored_as_not_condensing_is_asked_its_technology(
    hass: HomeAssistant,
) -> None:
    """A fixable error issue — control waits — whose one form asks low-temperature or standard,
    and the manual's lowest water with no default; a value the curve cannot take is refused on
    its field. The answer is stored with the technology it was entered for, "not condensing"
    kept beside it; the setup after it lets control go on, and the issue goes."""
    from homeassistant.helpers import issue_registry as ir

    from custom_components.vtherm_smart_boiler import _report_technology
    from custom_components.vtherm_smart_boiler.config import EntryConfig
    from custom_components.vtherm_smart_boiler.control_config import technology_missing
    from custom_components.vtherm_smart_boiler.repairs import BoilerTechnologyFlow

    registry = ir.async_get(hass)
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=NOT_CONDENSING_ENTRY)
    entry.add_to_hass(hass)
    _report_technology(hass, entry, EntryConfig.from_options(entry.options))
    issue_id = f"boiler_technology_missing_{entry.entry_id}"
    issue = registry.async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert (issue.is_fixable, issue.severity) == (True, ir.IssueSeverity.ERROR)
    assert issue.data == {"entry_id": entry.entry_id}
    flow = await async_create_fix_flow(hass, issue_id, issue.data)
    assert isinstance(flow, BoilerTechnologyFlow)
    flow.hass = hass
    form = await flow.async_step_init()
    assert (form["type"], form["step_id"], form["errors"]) == ("form", "answer", {})
    defaults = {str(marker): marker.default for marker in form["data_schema"].schema}
    assert set(defaults) == {"technology", "hard_min"}
    assert not any(callable(default) for default in defaults.values())  # nothing assumed
    assert form["description_placeholders"]["standard_supply_g36"] == "68 °C"
    # 64 °C at or above the curve's 62 °C at −15 °C: refused, nothing stored.
    refused = await flow.async_step_answer({"technology": "standard", "hard_min": 64.0})
    assert refused["errors"] == {"hard_min": "hard_min_not_below_design_flow"}
    assert entry.options == NOT_CONDENSING_ENTRY
    done = await flow.async_step_answer({"technology": "standard", "hard_min": 55.0})
    assert done["type"] == "create_entry"
    boiler, control = entry.options["boiler"], entry.options["control"]
    assert (boiler["technology"], boiler["condensing"]) == ("standard", False)
    assert (control["hard_min"], control["hard_min_for"]) == (55.0, "standard")
    config = EntryConfig.from_options(entry.options)
    assert not technology_missing(config.control)
    assert config.control.loop.control.limits.hard_min == 55.0
    _report_technology(hass, entry, config)  # the setup after the answer
    assert registry.async_get_issue(DOMAIN, issue_id) is None


async def test_the_technology_is_asked_in_home_assistants_unit(hass: HomeAssistant) -> None:
    """In °F the lowest water is asked in °F and stored in °C; a lost entry aborts."""
    from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

    from custom_components.vtherm_smart_boiler.repairs import BoilerTechnologyFlow

    hass.config.units = US_CUSTOMARY_SYSTEM
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=NOT_CONDENSING_ENTRY)
    entry.add_to_hass(hass)
    flow = BoilerTechnologyFlow(entry.entry_id)
    flow.hass = hass
    form = await flow.async_step_init()
    number = next(marker for marker in form["data_schema"].schema if str(marker) == "hard_min")
    assert form["data_schema"].schema[number].config["unit_of_measurement"] == "°F"
    done = await flow.async_step_answer({"technology": "low_temperature", "hard_min": 104.0})
    assert done["type"] == "create_entry"
    assert entry.options["control"]["hard_min"] == 40.0
    assert entry.options["control"]["hard_min_for"] == "low_temperature"
    lost = BoilerTechnologyFlow("missing")
    lost.hass = hass
    aborted = await lost.async_step_init()
    assert (aborted["type"], aborted["reason"]) == ("abort", "not_running")


async def test_condensing_entries_and_monitoring_get_no_technology_question(
    hass: HomeAssistant,
) -> None:
    """Condensing entries are untouched; an entry that only monitors keeps monitoring, asked
    nothing; the issue an answered entry had goes."""
    from homeassistant.helpers import issue_registry as ir

    from custom_components.vtherm_smart_boiler import _report_technology
    from custom_components.vtherm_smart_boiler.config import EntryConfig

    registry = ir.async_get(hass)
    for boiler in (
        {"class": "flow_setpoint", "condensing": True},
        {"class": "flow_setpoint", "condensing": False, "technology": "standard"},
        {"connection": "opentherm_gw", "control_mode": "monitor", "condensing": False},
    ):
        options = {**NOT_CONDENSING_ENTRY, "boiler": boiler}
        entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
        entry.add_to_hass(hass)
        _report_technology(hass, entry, EntryConfig.from_options(options))
        assert (
            registry.async_get_issue(DOMAIN, f"boiler_technology_missing_{entry.entry_id}") is None
        )
