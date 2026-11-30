"""J4's T4 and T5 (I14.8, ``devenv/j4/rooms.py``) on VT 10.6.5's real flows and the plugin, over
Home Assistant's REST API as on a test instance — nothing connects anywhere. T4's thermostats: a
second device's in the living room and a parent over it and the room's valve thermostat, made by
``setup_instance.vt_device`` and ``vt_parent``; the plugin recognises the parent, counts its
children as rooms and names the room by it, and raises no issue for it. T5's steps: the bath
unticked in VT raises the issue naming it; the runner's repair walk marks it outside the boiler on
its circuit; the issue goes; the circuit's form undoes it."""

from __future__ import annotations

import importlib
import sys
from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
import yaml
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from .j4_inprocess import stand_in_lib
from .test_j4_setup import _rest

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DEVENV = Path(__file__).resolve().parents[2] / "devenv"
DOMAIN = "vtherm_smart_boiler"


@pytest.fixture
def j4(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Any, Any, Any]]:
    """The runner's ``setup_instance``, ``rooms`` and ``walk``, loaded from ``devenv/j4`` with the
    stand-in ``lib``; sys.modules as it was after."""
    monkeypatch.syspath_prepend(str(DEVENV / "j4"))
    before = set(sys.modules)
    monkeypatch.setitem(sys.modules, "lib", stand_in_lib())
    setup = importlib.import_module("setup_instance")
    rooms = importlib.import_module("rooms")
    yield setup, rooms, importlib.import_module("walk")
    for name in set(sys.modules) - before:
        del sys.modules[name]


async def _installation(hass: HomeAssistant, hass_client: Any, setup: Any) -> tuple[Any, Any]:
    """The gateway's configuration as on instance 1 — its helpers, the simulator — and its
    installation through the real flows (the bedroom on TPI: the vendored SmartPI does not
    register with VT 10.6.5, ``test_j4_setup.py``)."""
    from custom_components.versatile_thermostat.vtherm_central_api import VersatileThermostatAPI

    VersatileThermostatAPI.get_vtherm_api(hass)
    config = yaml.safe_load((DEVENV / "config" / "configuration.yaml").read_text())
    assert await async_setup_component(
        hass, "input_boolean", {"input_boolean": config["input_boolean"]}
    )
    assert await async_setup_component(hass, "boiler_sim", {"boiler_sim": config["boiler_sim"]})
    for domain in ("versatile_thermostat", DOMAIN, "repairs"):
        assert await async_setup_component(hass, domain, {})
    await hass.async_block_till_done()
    rest = await _rest(hass, hass_client)

    async def state(entity_id: str) -> dict[str, Any] | None:
        found = hass.states.get(entity_id)
        return None if found is None else {"state": found.state}

    await setup.set_up(rest, state, "starts")
    await hass.async_block_till_done()
    # VT hands a thermostat to the plugin when it starts: those started before the plugin's
    # entry existed only after VT reloads them — the setup script restarts Home Assistant.
    for vt in hass.config_entries.async_entries(setup.VT):
        assert await hass.config_entries.async_reload(vt.entry_id)
    await hass.async_block_till_done()
    (entry,) = hass.config_entries.async_entries(DOMAIN)
    return rest, entry


async def _refreshed(hass: HomeAssistant) -> None:
    """The plugin's next refresh, where it reads VT's rooms again."""
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=2))
    await hass.async_block_till_done()


def _not_counted(hass: HomeAssistant, entry: Any) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(
        DOMAIN, f"vt_thermostats_not_counted_{entry.entry_id}"
    )


async def test_t4s_parent_over_two_children_is_recognised(
    hass: HomeAssistant, hass_client: Any, j4: tuple[Any, Any, Any]
) -> None:
    """VT's flows take T4's thermostats as the runner makes them; the plugin counts the two
    children as rooms, not the parent, names their room by the parent, and raises no issue."""
    from custom_components.vtherm_smart_boiler.vtherm_link import parents

    setup, rooms, _walk = j4
    rest, entry = await _installation(hass, hass_client, setup)
    living, heater, parent = (f"climate.{z}" for z in (rooms.LIVING, rooms.HEATER, rooms.PARENT))
    await setup.run_flow(rest, setup.VT, rooms.heater_steps())
    await hass.async_block_till_done()
    await setup.run_flow(rest, setup.VT, rooms.parent_steps())
    await hass.async_block_till_done()
    await _refreshed(hass)
    found = parents(hass)
    assert set(found) == {parent}
    assert set(found[parent]) == {living, heater}
    link = entry.runtime_data.link
    assert {living, heater} <= set(link.rooms())
    assert parent not in link.rooms()
    assert link.not_counted() == []
    assert _not_counted(hass, entry) is None
    assert link.zone_names([living, heater]) == [rooms.PARENT]  # one room, the parent's name
    # The parent's setpoint reaches the children, as T4 makes the living room the critical one.
    await hass.services.async_call(
        "climate", "set_hvac_mode", {"entity_id": parent, "hvac_mode": "heat"}, blocking=True
    )
    await hass.services.async_call(
        "climate", "set_temperature", {"entity_id": parent, "temperature": 24.0}, blocking=True
    )
    await hass.async_block_till_done()
    for child in (living, heater):
        shown = hass.states.get(child)
        assert shown is not None
        assert shown.attributes["temperature"] == 24.0, child


async def test_t5s_repair_marks_a_zone_outside_the_boiler_and_the_circuit_undoes_it(
    hass: HomeAssistant, hass_client: Any, j4: tuple[Any, Any, Any]
) -> None:
    """The bath unticked in VT's own form: the issue names it; the runner's walk through the
    repair marks it outside the boiler on the circuit, and the issue goes; ticked again in VT
    and the mark emptied in the circuit's form, the bath is a room again, with no issue."""
    setup, rooms, walk = j4
    rest, entry = await _installation(hass, hass_client, setup)
    bath = f"climate.{rooms.BATH}"
    vt_bath = next(e for e in hass.config_entries.async_entries(setup.VT) if e.title == rooms.BATH)
    assert await walk.set_vt_fields(rest, vt_bath.entry_id, "main", rooms.UNTICKED)
    await hass.async_block_till_done()
    await _refreshed(hass)
    issue = _not_counted(hass, entry)
    assert issue is not None
    assert issue.translation_placeholders == {"zones": rooms.BATH}
    done = await rooms.outside_boiler(rest, issue.issue_id, [bath])
    assert done["type"] == "create_entry", done
    await hass.async_block_till_done()
    (entry,) = hass.config_entries.async_entries(DOMAIN)
    assert entry.options["circuits"][0]["outside_boiler"] == [bath]
    await _refreshed(hass)
    assert _not_counted(hass, entry) is None
    assert bath not in entry.runtime_data.link.rooms()
    # Undone: ticked again in VT, the mark emptied in the circuit's form.
    assert await walk.set_vt_fields(rest, vt_bath.entry_id, "main", rooms.TICKED)
    await walk.save_options(rest, entry.entry_id, rooms.NOT_OUTSIDE, ("circuit_1",))
    await hass.async_block_till_done()
    await _refreshed(hass)
    (entry,) = hass.config_entries.async_entries(DOMAIN)
    assert not entry.options["circuits"][0].get("outside_boiler")
    assert bath in entry.runtime_data.link.rooms()
    assert _not_counted(hass, entry) is None
