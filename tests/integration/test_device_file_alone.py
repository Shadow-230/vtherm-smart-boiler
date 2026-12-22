"""T10 of the device templates (``docs/en/development/plans/plan-t-device-templates-2.md``): a new
device is a file and its translated name, with no Python change.

The proof is a device file that ships nowhere. Each test writes it, beside the shipped files, into a
folder of its own that it points the loader to, and adds its route's name to the translations as a
translation file would carry it. Its route's id is one the code does not name (``Connection``), so
whatever the form offers for it, what it can do, its forms, its safety layer, its writing and its
readings can only come from the file. Where it differs from the shipped files it is told apart: its
setpoint lapses and is repeated every 20 s, its heating switch is held, both fixed, no tick is
asked. The owner chose this proof over a shipped DIYLess file (2026-12-05): a DIYLess flashed with
ESPHome is served by the ``esphome`` route.

Then the file goes — a later version without it, or a file that fails its check — and an entry that
stored its route is still read and set up: it monitors only, with T4's blocker, and a hand-back
owed goes out through the write path the boiler was taken with."""

# The control tests' ``rig`` fixture is imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import translation
from homeassistant.helpers.translation import async_get_translations
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler import config_flow as flow
from custom_components.vtherm_smart_boiler import device_template_loader as loader
from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.control_config import (
    DEVICE_FILE_NOT_CHECKED,
    Connection,
    ConnectionReadings,
    offered_connections,
    readings_for,
)

from .test_config_flow import (
    answer_panels,
    create_entry,
    entities,  # noqa: F401  (a fixture)
    form_default,
    open_item,
    select_options,
)
from .test_control import (  # the rig fixture comes with them
    EXPECTED,
    LOWEST,
    FakeNumber,
    FakeSwitch,
    Rig,
    add_entry,
    blockers,
    options,
    restorable,
    rig,  # noqa: F401
    seed_stores,
    set_up,
    taken_with,
    unit_of,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

ROUTE = "example_master"
NAME = "Example OpenTherm master (a test's own)"
# The test's own device: an OpenTherm master on Home Assistant's side whose setpoint lapses
# within a minute and is repeated every 20 s, with a held heating switch — written as the
# shipped files are, checked by the same rules.
DEVICE_FILE = f"""\
schema_version: 1
id: {ROUTE}
name_key: selector.connection.options.{ROUTE}
protocol: opentherm
behaviour:
  topologies: [virtual]
  setpoint: {{write_type: expiring, fixed: true, expires_after_s: 60, repeat_every_s: 20}}
  ch: {{write_type: held, fixed: true, off_method: switch}}
  hand_back: {{method: value, confirmed_by: entity_read_back}}
  on_ha_stop: {{effect: setpoint_lapses, within_s: 60}}
  dhw:
    write: none
    active_source: status_bit
    enable_kept_by: device
    flow_during_draw: unknown
    signals: [active, temperature]
  fault_details: {{needs_indication: false}}
access:
  - id: {ROUTE}
    integration: esphome
    verified: none
    boiler_class: flow_setpoint
    control_modes: [full, monitor]
    transport: {{type: entity}}
    readings:
      report_mode: on_change
      repeat_warning: {{platform: esphome, after_s: 21600}}
    texts: {{hint: selector.signal_hint.options.esphome}}
"""
# The shipped routes as the form offers them (T2's record), the new one before the catch-alls;
# never the boiler module's, kept as another name (T11).
OFFERED = [
    "opentherm_gw",
    "otgw_mqtt",
    "esphome",
    "ems_esp",
    "relay",
    ROUTE,
    "other_entity",
    "read_only",
]


def device_files(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *, new: str | None) -> Path:
    """The run's device files: the shipped ones and, unless ``None``, the test's own as
    ``new`` gives it — the loader pointed to their folder. The run reads them at its next use."""
    folder = tmp_path / "device_templates"
    folder.mkdir()
    for path in loader.FOLDER.glob("*.yaml"):
        (folder / path.name).write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    if new is not None:
        (folder / f"{ROUTE}.yaml").write_text(new, encoding="utf-8")
    read = loader.load_templates
    monkeypatch.setattr(loader, "load_templates", lambda: read(folder))
    return folder


def with_its_name(monkeypatch: pytest.MonkeyPatch) -> None:
    """The route's translated name, added to the plugin's English translations as its file
    would carry it: ``selector.connection.options.<route>``."""
    load = translation._load_translations_files_by_language

    def loaded(files: dict[str, dict[str, Path]]) -> dict[str, dict[str, Any]]:
        found = load(files)
        own = found.get("en", {}).get(DOMAIN)
        if own is not None:
            names = own["selector"]["connection"]["options"]
            names[ROUTE] = NAME
        return found

    monkeypatch.setattr(translation, "_load_translations_files_by_language", loaded)


async def test_the_form_offers_a_new_device_by_its_file_and_its_name(
    hass: HomeAssistant,
    entities: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """The file passes the shipped files' check and its name is translated; the first panel
    offers the route by the files' order, its name the translations'; an entry stores it, and
    its mode, class, write path, write types, interface and hint are the file's."""
    assert ROUTE not in {connection.value for connection in Connection}  # the code never names it
    folder = device_files(monkeypatch, tmp_path, new=DEVICE_FILE)
    assert (await hass.async_add_executor_job(loader.load_templates)).broken == ()
    with_its_name(monkeypatch)
    names = await async_get_translations(hass, "en", "selector", {DOMAIN})
    assert names[f"component.{DOMAIN}.selector.connection.options.{ROUTE}"] == NAME
    entry_id = await create_entry(hass, entities, "simple", ("living",), panels=True)
    result = await open_item(hass, entry_id, "connection")
    assert select_options(result, "connection") == OFFERED
    field = next(v for m, v in result["data_schema"].schema.items() if str(m) == "connection")
    assert field.config["translation_key"] == "connection"  # its name: the key above
    hass.config_entries.options.async_abort(result["flow_id"])
    await answer_panels(hass, entry_id, ROUTE, "full")
    entry = hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    stored = dict(entry.options)
    boiler = stored["boiler"]
    assert (boiler["connection"], boiler["control_mode"]) == (ROUTE, "full")
    assert boiler["class"] == "flow_setpoint"
    assert flow.modes_offered(stored) == ["full", "monitor"]
    assert flow.connection_path(stored) == "entity"
    assert flow.fixed_write_types(stored) == {"write_type": "expiring", "ch_write_type": "held"}
    assert flow.interface_fields(stored) == ["restart_entity"]  # the file's topology: virtual
    result = await open_item(hass, entry_id, "heating")
    path = loader.FOLDER.parent / "translations/en.json"
    hint = json.loads(path.read_text(encoding="utf-8"))["selector"]["signal_hint"]["options"]
    assert result["description_placeholders"]["hint"] == hint["esphome"]
    hass.config_entries.options.async_abort(result["flow_id"])
    await hass.async_block_till_done()

    # The file gone, the next run reads the files again: the route is no longer offered, its
    # connection asked again; the entry that stored it monitors only, its mode kept beside
    # monitoring only — it waits for the file (T4).
    (folder / f"{ROUTE}.yaml").unlink()
    hass.data.pop(loader.DATA_KEY)
    result = await open_item(hass, entry_id, "connection")
    assert ROUTE not in select_options(result, "connection")
    assert form_default(result, "connection") is None  # not passed off as a known one
    hass.config_entries.options.async_abort(result["flow_id"])
    assert flow.modes_offered(dict(entry.options)) == ["full", "monitor"]
    result = await open_item(hass, entry_id, "mode")
    assert select_options(result, "control_mode") == ["full", "monitor"]
    assert form_default(result, "control_mode") == "full"
    hass.config_entries.options.async_abort(result["flow_id"])
    await hass.async_block_till_done()


def device_options(rig: Rig, number: FakeNumber, switch: FakeSwitch) -> dict[str, Any]:
    """Control through the test's device: its setpoint number and heating switch, held as
    stored — the file fixes them otherwise —, handed back to 50 °C; no tick given."""
    control = {
        "write_path": "entity",
        "setpoint_entity": number.entity_id,
        "write_type": "held",
        "ch_entity": switch.entity_id,
        "ch_write_type": "held",
        "hand_back": "value",
        "hand_back_value": 50,
        "hand_back_value_effect": "own_control",
        "confirmed_entity": number.entity_id,
        "topology": "virtual",
    }
    entry_options = options(rig.zones, **control)
    entry_options["boiler"] |= {"connection": ROUTE, "control_mode": "full"}
    return entry_options


async def test_an_entry_runs_the_new_device_as_its_file_says(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Control starts on the route with no tick (ESPHome's file asks one); the setpoint lapses
    as the file says, so it is repeated every 20 s, though a held type was stored; heating stops
    by its switch, the setpoint left as it is; switching off hands back the value; the readings
    warn of an ESPHome sensor that never repeats."""
    device_files(monkeypatch, tmp_path, new=DEVICE_FILE)
    number, switch = FakeNumber(rig.hass), FakeSwitch(rig.hass)
    number.register()
    switch.register()
    await set_up(rig, add_entry(rig, device_options(rig, number, switch)))
    assert ROUTE in offered_connections()
    assert blockers(rig) == []
    unit = unit_of(rig)
    assert unit.options.connection == ROUTE
    assert unit.options.loop.setpoint_guard.keepalive_s == 20.0
    assert rig.entry is not None
    readings = rig.entry.runtime_data.readings
    assert (readings.repeat_platform, readings.repeat_after_s) == ("esphome", 21600.0)
    await rig.switch(True)
    assert number.writes[-1] == EXPECTED
    assert switch.writes[-1] is True
    count = len(number.writes)
    await rig.advance(60)
    assert len(number.writes) - count >= 3  # repeated every 20 s: it lapses within a minute
    assert set(number.writes[count:]) == {EXPECTED}
    rig.zones.set("living", hvac_action="idle", valve_open_percent=0, on_percent=0.0)
    await rig.advance(130)  # VT's "off" held 2 min (I12.23, I17.1)
    assert switch.writes[-1] is False  # off by its switch
    assert 0.0 not in number.writes
    await rig.switch(False)
    assert number.writes[-1] == 50.0  # the hand-back value
    assert not unit.hand_back_owed


@pytest.mark.parametrize("file", ["removed", "broken"])
async def test_without_its_file_the_entry_monitors_and_hands_back(
    rig: Rig,
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    file: str,
) -> None:
    """The last run held the boiler through the route (a crash, control on); this run gives no
    checked file for it — a later version without it, or a file that fails its check. The entry
    is read and set up: the owed hand-back goes out at the start through the entity the boiler
    was taken with, and control stays off with T4's blocker — switching it on is refused,
    nothing more is written. The monitor runs, with no readings of the route's own."""
    broken = DEVICE_FILE.replace("off_method: switch", "off_method: switch, max_c: 90")
    device_files(monkeypatch, tmp_path, new=None if file == "removed" else broken)
    number, switch = FakeNumber(rig.hass), FakeSwitch(rig.hass)
    number.register()
    switch.register()
    entry_options = device_options(rig, number, switch)
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=entry_options)
    entry.add_to_hass(rig.hass)
    held = taken_with(rig, **entry_options["control"])
    seed_stores(hass_storage, entry, restorable(rig, taken_with=held), "0.2.2")
    await set_up(rig, entry)
    await rig.advance(10)
    assert ROUTE not in offered_connections()
    # Handed back first, through the entity it was taken with: the lowest, then the value.
    assert number.writes == [LOWEST, 50.0]
    unit = unit_of(rig)
    assert not unit.holding
    assert not unit.hand_back_owed
    assert blockers(rig) == [DEVICE_FILE_NOT_CHECKED]
    with pytest.raises(ServiceValidationError) as err:
        await rig.switch(True)
    assert err.value.translation_key == f"blocked_{DEVICE_FILE_NOT_CHECKED}"
    count = len(number.writes), len(switch.writes)
    await rig.advance(60)
    assert (len(number.writes), len(switch.writes)) == count
    assert not unit.holding
    assert rig.state("binary_sensor", "connection").state == "on"  # the monitor runs
    assert entry.runtime_data.readings == ConnectionReadings()
    assert readings_for(ROUTE, "entity") == ConnectionReadings()
