"""J4's T4 and T5 (I14.8, ``devenv/j4/rooms.py``) on VT 10.6.5's real flows and the plugin, over
Home Assistant's REST and WebSocket APIs as on a test instance — nothing connects anywhere. T4's
thermostats: a second device's in the living room and a parent over it and the room's valve
thermostat, made by ``setup_instance.vt_device`` and ``vt_parent``; the plugin recognises the
parent, counts its children as rooms and names the room by it, and raises no issue for it. T5's
steps: the bath unticked in VT raises the issue naming it; the runner's repair walk marks it
outside the boiler on its circuit; the issue goes; the circuit's form undoes it.

L28 (J4 on qas 65d4f8d): the scenarios' room checks read the plugin's diagnostics, whose entity IDs
are redacted, so some could never pass and some never fail. They read the rooms from the Boiler
page's installation command and the mark from the circuit's own form now; here they pass on the
plugin, and each fails on the fault it is there to find."""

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

from .j4_inprocess import forget_runner_modules, stand_in_lib
from .test_j4_setup import _rest

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DEVENV = Path(__file__).resolve().parents[2] / "devenv"
DOMAIN = "vtherm_smart_boiler"


@pytest.fixture
def j4(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Any, Any, Any]]:
    """The runner's ``setup_instance``, ``rooms`` and ``walk``, loaded from ``devenv/j4`` with the
    stand-in ``lib``; the runner's modules gone from sys.modules after, the plugin's kept
    (``forget_runner_modules``)."""
    monkeypatch.syspath_prepend(str(DEVENV / "j4"))
    before = set(sys.modules)
    monkeypatch.setitem(sys.modules, "lib", stand_in_lib())
    setup = importlib.import_module("setup_instance")
    rooms = importlib.import_module("rooms")
    yield setup, rooms, importlib.import_module("walk")
    forget_runner_modules(before)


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
    for domain in ("versatile_thermostat", DOMAIN, "repairs", "diagnostics"):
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
    """The first issue of a thermostat VT's central boiler does not count — one per thermostat,
    its ID ending in the thermostat's registry key (I24)."""
    prefix = f"vt_thermostats_not_counted_{entry.entry_id}_"
    return next(
        (
            found
            for (domain, issue_id), found in ir.async_get(hass).issues.items()
            if domain == DOMAIN and issue_id.startswith(prefix)
        ),
        None,
    )


class Ha:
    """The runner's ``HA`` as T4's and T5's room checks use it: Home Assistant's REST API — the
    diagnostics, the options flow, the entries — and its WebSocket API — the Boiler page's
    command, the repair issues —, as an administrator."""

    def __init__(self, rest: Any, socket: Any) -> None:
        self._rest, self._socket, self._id = rest, socket, 0

    async def rest(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> tuple[int, Any]:
        result: tuple[int, Any] = await self._rest(method, path, body)
        return result

    async def ws_cmd(self, payload: dict[str, Any]) -> Any:
        self._id += 1
        await self._socket.send_json({**payload, "id": self._id})
        while True:
            reply = await self._socket.receive_json()
            if reply.get("id") == self._id and reply.get("type") == "result":
                break
        if not reply.get("success", True):
            raise RuntimeError(f"{payload['type']}: {reply.get('error')}")
        return reply.get("result")

    async def issues(self) -> list[dict[str, Any]]:
        found = await self.ws_cmd({"type": "repairs/list_issues"})
        return [
            i
            for i in found["issues"]
            if i.get("domain") == DOMAIN and not i.get("dismissed_version")
        ]

    async def entry(self, domain: str, title: str | None = None) -> dict[str, Any]:
        _status, entries = await self.rest("GET", "/api/config/config_entries/entry")
        return next(
            e for e in entries if e["domain"] == domain and (title is None or e["title"] == title)
        )


class Checked:
    """The runner's ``Run`` as the room checks use it: its checks and notes."""

    def __init__(self, ha: Ha) -> None:
        self.ha = ha
        self.notes: list[str] = []
        self.ok = True

    def check(self, cond: bool, what: str) -> bool:
        self.notes.append(("ok   " if cond else "FAIL ") + what)
        self.ok &= bool(cond)
        return bool(cond)

    def note(self, what: str) -> None:
        self.notes.append("     " + what)


def _failed(r: Checked) -> list[str]:
    """What failed, each check's words before its colon."""
    return [n.removeprefix("FAIL ").split(":")[0] for n in r.notes if n.startswith("FAIL ")]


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
    assert issue.translation_placeholders == {"zone": rooms.BATH, "entity": bath}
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


# --- L28: the scenarios' own room checks, passing and failing ----------------------------------


async def test_t4s_room_checks_pass_and_find_the_parent_counted_or_not_recognised(
    hass: HomeAssistant,
    hass_client: Any,
    hass_ws_client: Any,
    j4: tuple[Any, Any, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T4's checks on the plugin's real answers pass — the rooms by real entity IDs, where the
    diagnostics give ``entity_N`` —; the parent counted as a room fails the rooms' check, and
    the parent taken for a forgotten tick fails the count's and the issue's."""
    from custom_components.vtherm_smart_boiler import vtherm_link
    from custom_components.vtherm_smart_boiler.vtherm_link import VThermLink

    setup, rooms, _walk = j4
    rest, _entry = await _installation(hass, hass_client, setup)
    r = Checked(Ha(rest, await hass_ws_client(hass)))
    living, parent = f"climate.{rooms.LIVING}", f"climate.{rooms.PARENT}"
    before = await rooms.page_rooms(r)
    assert living in before
    _counted, not_counted = await rooms.counts(r)
    await setup.run_flow(rest, setup.VT, rooms.heater_steps())
    await hass.async_block_till_done()
    await setup.run_flow(rest, setup.VT, rooms.parent_steps())
    await hass.async_block_till_done()
    await _refreshed(hass)

    await rooms.check_parent(r, before, not_counted)
    assert r.ok, r.notes
    found = await rooms.diagnostics(r)
    assert found["rooms"]
    assert all(room.startswith("entity_") for room in found["rooms"])  # what T4 compared

    counted = VThermLink.rooms
    with monkeypatch.context() as patch:
        patch.setattr(VThermLink, "rooms", lambda self: sorted({*counted(self), parent}))
        wrong = Checked(r.ha)
        await rooms.check_parent(wrong, before, not_counted)
    assert _failed(wrong) == ["the children are rooms, the parent is not"], wrong.notes

    monkeypatch.setattr(vtherm_link, "parents", lambda hass: {})
    await _refreshed(hass)
    wrong = Checked(r.ha)
    await rooms.check_parent(wrong, before, not_counted)
    assert _failed(wrong) == ["the parent is no forgotten tick", "no issue for the parent"], (
        wrong.notes
    )


async def test_t5s_room_checks_pass_and_find_the_bath_counted_or_its_mark_gone(
    hass: HomeAssistant,
    hass_client: Any,
    hass_ws_client: Any,
    j4: tuple[Any, Any, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T5's checks on the plugin's real answers pass, after the repair and at the end; the
    bath counted as a room though marked outside fails the rooms' check; at the end, the bath
    not a room again fails it, and the mark gone fails the check after the repair."""
    from custom_components.vtherm_smart_boiler.vtherm_link import VThermLink

    setup, rooms, walk = j4
    rest, entry = await _installation(hass, hass_client, setup)
    r = Checked(Ha(rest, await hass_ws_client(hass)))
    bath = f"climate.{rooms.BATH}"
    before = await rooms.page_rooms(r)
    assert bath in before
    vt_bath = next(e for e in hass.config_entries.async_entries(setup.VT) if e.title == rooms.BATH)
    assert await walk.set_vt_fields(rest, vt_bath.entry_id, "main", rooms.UNTICKED)
    await hass.async_block_till_done()
    await _refreshed(hass)
    assert rooms.BATH in await rooms.named_not_counted(r)
    issue = _not_counted(hass, entry)
    assert issue is not None
    done = await rooms.outside_boiler(rest, issue.issue_id, [bath])
    assert done["type"] == "create_entry", done
    await hass.async_block_till_done()
    await _refreshed(hass)

    await rooms.check_outside(r, entry.entry_id, before)
    assert r.ok, r.notes
    counted = VThermLink.rooms
    with monkeypatch.context() as patch:
        patch.setattr(VThermLink, "rooms", lambda self: sorted({*counted(self), bath}))
        wrong = Checked(r.ha)
        await rooms.check_outside(wrong, entry.entry_id, before)
    assert _failed(wrong) == ["no room"], wrong.notes

    assert await walk.set_vt_fields(rest, vt_bath.entry_id, "main", rooms.TICKED)
    await walk.save_options(rest, entry.entry_id, rooms.NOT_OUTSIDE, (rooms.CIRCUIT,))
    await hass.async_block_till_done()
    await _refreshed(hass)
    r = Checked(r.ha)
    await rooms.check_undone(r, entry.entry_id, before)
    assert r.ok, r.notes
    with monkeypatch.context() as patch:
        patch.setattr(VThermLink, "rooms", lambda self: [z for z in counted(self) if z != bath])
        wrong = Checked(r.ha)
        await rooms.check_undone(wrong, entry.entry_id, before)
    assert _failed(wrong) == ["the bath a room again"], wrong.notes
    # The mark gone — as a repair that kept nothing would leave it — fails the repair's checks.
    wrong = Checked(r.ha)
    await rooms.check_outside(wrong, entry.entry_id, before)
    assert _failed(wrong) == ["marked outside the boiler on its circuit", "no room"], wrong.notes
