"""I19.7: the settings window saved over a change made while it was open. It saved the copy it
took when it opened, so a rename the plugin followed, a repair or the Boiler page's save made
meanwhile was undone. Its save now stops where the stored options differ from those it opened
with, and saves nothing; with no change meanwhile it saves as before. The page's own save, which
opens its own window as it saves, is the WebSocket tests'.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import FakeBoiler, FakeZones
from .test_setup import entry_for, setup

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

CHANGED_MEANWHILE = "changed_meanwhile"


async def edited_window(hass: HomeAssistant, entry_id: str) -> str:
    """A settings window opened and edited — the level of detail set to advanced — and left
    open at its menu; its flow's ID."""
    manager = hass.config_entries.options
    menu = await manager.async_init(entry_id)
    assert menu["type"] is FlowResultType.MENU, menu
    item = next(i for i in menu["menu_options"] if i in ("level", "level_hidden"))
    form = await manager.async_configure(menu["flow_id"], {"next_step_id": item})
    assert form["step_id"] == "level", form
    back = await manager.async_configure(menu["flow_id"], {"level": "advanced"})
    assert back["type"] is FlowResultType.MENU, back
    return str(menu["flow_id"])


async def save(hass: HomeAssistant, flow_id: str) -> dict[str, Any]:
    """The window's "Save and finish"."""
    result = await hass.config_entries.options.async_configure(flow_id, {"next_step_id": "save"})
    await hass.async_block_till_done()
    return dict(result)


def assert_refused(hass: HomeAssistant, result: dict[str, Any]) -> None:
    """Stopped with its reason; no window left open."""
    assert (result["type"], result.get("reason")) == (FlowResultType.ABORT, CHANGED_MEANWHILE)
    assert hass.config_entries.options.async_progress() == []


def added(hass: HomeAssistant, options: dict[str, Any]) -> MockConfigEntry:
    """An entry with ``options``, not set up: no writer of the plugin's runs for it."""
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    return entry


MONITORING = {
    "signals": {"flame": "binary_sensor.flame", "flow": "sensor.flow"},
    "parameters": {"boiler_min_power": 4.0, "boiler_max_power": 25.0},
}


@pytest.mark.parametrize("meanwhile", ["nothing", "the same options", "changed and changed back"])
async def test_a_window_with_nothing_changed_meanwhile_saves(
    hass: HomeAssistant, meanwhile: str
) -> None:
    """No change since the window opened — nothing written, the same options written again, or a
    change undone before the save: the save stores the window's edit, as before."""
    entry = added(hass, MONITORING)
    flow_id = await edited_window(hass, entry.entry_id)
    update = hass.config_entries.async_update_entry
    if meanwhile == "the same options":
        update(entry, options=dict(entry.options))
    elif meanwhile == "changed and changed back":
        update(entry, options={**entry.options, "level": "advanced"})
        update(entry, options=MONITORING)
    result = await save(hass, flow_id)
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    assert entry.options["level"] == "advanced"
    assert entry.options["signals"] == MONITORING["signals"]


async def test_a_rename_followed_meanwhile_is_kept(hass: HomeAssistant, zones: FakeZones) -> None:
    """A boiler signal's entity renamed while the window is open: the plugin follows it into the
    stored options (and reloads). The window's save would put the old ID back: it stops, and the
    new ID stays; the window's edit is not saved."""
    registry = er.async_get(hass)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    flow = registry.async_get_or_create(
        "sensor", "fake_boiler", "flow", suggested_object_id="fake_boiler_flow"
    )
    assert flow.entity_id == boiler.entity(Signal.FLOW)
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    entry = entry_for(boiler, zones)
    await setup(hass, entry)
    flow_id = await edited_window(hass, entry.entry_id)
    registry.async_update_entity(flow.entity_id, new_entity_id="sensor.boiler_flow")
    await hass.async_block_till_done()
    followed = dict(entry.options)
    assert followed["signals"]["flow"] == "sensor.boiler_flow"
    assert_refused(hass, await save(hass, flow_id))
    assert dict(entry.options) == followed
    assert "level" not in entry.options


NOT_CONDENSING = {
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


class _Link:
    """VT's link as the outside-boiler repair reads it: one thermostat VT's boiler does not
    count."""

    def not_counted(self, outside: Any) -> list[str]:
        return ["climate.stairs"]

    def zone_name(self, entity: str) -> str:
        return "Stairs"

    def zone_names(self, entities: list[str]) -> list[str]:
        return ["Stairs" for _ in entities]


async def repaired(hass: HomeAssistant, repair: str, entry: MockConfigEntry) -> None:
    """``repair``'s fix flow answered, as the user answers it in Repairs: it stores its answer
    in the entry's options at once."""
    from custom_components.vtherm_smart_boiler import repairs

    if repair == "changed_default":
        flow: Any = repairs.ChangedDefaultFlow(entry.entry_id, "flue_gas_warning")
        flow.hass = hass
        done = await flow.async_step_keep()
    elif repair == "technology":
        flow = repairs.BoilerTechnologyFlow(entry.entry_id)
        flow.hass = hass
        done = await flow.async_step_answer({"technology": "standard", "hard_min": 55.0})
    else:
        entry.runtime_data = SimpleNamespace(  # the running entry, as the repair reads it
            link=_Link(),
            config=SimpleNamespace(installation=SimpleNamespace(outside_zones=())),
        )
        flow = repairs.OutsideBoilerFlow(entry.entry_id)
        flow.hass = hass
        done = await flow.async_step_choose({"outside_boiler": ["climate.stairs"]})
    assert done["type"] == "create_entry", done


@pytest.mark.parametrize("repair", ["changed_default", "technology", "outside_boiler"])
async def test_a_repair_made_meanwhile_is_kept(hass: HomeAssistant, repair: str) -> None:
    """Each repair that stores its answer in the options — a changed default kept, the boiler's
    technology, a thermostat marked outside VT's boiler — answered while the window is open: the
    window's save stops, and the repair's answer stays."""
    from custom_components.vtherm_smart_boiler.changed_defaults import migrate

    if repair == "changed_default":
        options = migrate(
            {
                **MONITORING,
                "signals": {**MONITORING["signals"], "flue_gas": "sensor.flue"},
                "monitor": {"flue_gas_warning": 95.0, "flue_gas_alarm": 110.0},
            }
        )
    elif repair == "technology":
        options = NOT_CONDENSING
    else:
        options = {**MONITORING, "circuits": [{"id": "main"}]}
    entry = added(hass, options)
    flow_id = await edited_window(hass, entry.entry_id)
    await repaired(hass, repair, entry)
    answered = dict(entry.options)
    assert answered != options
    assert_refused(hass, await save(hass, flow_id))
    assert dict(entry.options) == answered
    assert "level" not in entry.options


@pytest.mark.parametrize(
    "written",
    [
        pytest.param({**MONITORING, "monitor": []}, id="a section of another shape"),
        pytest.param({}, id="nothing at all"),
        pytest.param(
            {"signals": {"flame": "sensor.flow", "flow": "binary_sensor.flame"}}, id="swapped"
        ),
    ],
)
async def test_wrong_missing_or_swapped_options_written_meanwhile_are_not_overwritten(
    hass: HomeAssistant, written: dict[str, Any]
) -> None:
    """Wrong (a section of another shape, as a hand edit leaves it), missing (no options at all)
    or mixed up (two signals swapped): whatever was stored meanwhile, the window does not put
    its own copy over it — it stops, and what was stored stays for the next window to show."""
    entry = added(hass, MONITORING)
    flow_id = await edited_window(hass, entry.entry_id)
    hass.config_entries.async_update_entry(entry, options=written)
    assert_refused(hass, await save(hass, flow_id))
    assert dict(entry.options) == written


async def test_of_two_windows_only_the_first_save_is_made(hass: HomeAssistant) -> None:
    """Two windows open on one entry, each with its own edit: the first saved, the second stops —
    it would undo the first — and the first's edit stays. A window opened after it saves its
    edit over both, as the message says."""
    entry = added(hass, MONITORING)
    first = await edited_window(hass, entry.entry_id)
    manager = hass.config_entries.options
    second = await manager.async_init(entry.entry_id)
    item = next(i for i in second["menu_options"] if i in ("level", "level_hidden"))
    await manager.async_configure(second["flow_id"], {"next_step_id": item})
    back = await manager.async_configure(
        second["flow_id"], {"level": "simple", "sidebar_page": False}
    )
    assert back["type"] is FlowResultType.MENU
    assert (await save(hass, first))["type"] is FlowResultType.CREATE_ENTRY
    saved_first = dict(entry.options)
    assert saved_first["level"] == "advanced"
    assert_refused(hass, await save(hass, str(second["flow_id"])))
    assert dict(entry.options) == saved_first
    again = await manager.async_init(entry.entry_id)
    item = next(i for i in again["menu_options"] if i in ("level", "level_hidden"))
    await manager.async_configure(again["flow_id"], {"next_step_id": item})
    await manager.async_configure(again["flow_id"], {"level": "advanced", "sidebar_page": False})
    assert (await save(hass, str(again["flow_id"])))["type"] is FlowResultType.CREATE_ENTRY
    assert (entry.options["level"], entry.options["sidebar_page"]) == ("advanced", False)


async def test_a_change_while_the_save_switches_control_is_kept(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The save itself waits while it switches control on or off; a change stored in that time
    is not saved over either: the save stops after it."""
    from custom_components.vtherm_smart_boiler.config_flow import SmartBoilerOptionsFlow

    entry = added(hass, MONITORING)
    flow_id = await edited_window(hass, entry.entry_id)
    renamed = {**MONITORING, "signals": {**MONITORING["signals"], "flow": "sensor.boiler_flow"}}

    async def switching(self: Any) -> None:
        hass.config_entries.async_update_entry(entry, options=renamed)  # the rename, say

    monkeypatch.setattr(SmartBoilerOptionsFlow, "_async_apply_wish", switching)
    assert_refused(hass, await save(hass, flow_id))
    assert dict(entry.options) == renamed
