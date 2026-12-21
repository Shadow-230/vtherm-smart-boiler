"""J4's setup script (I12.28, ``devenv/j4/setup_instance.py``) walked through the real flows:
VT 10.6.5's central configuration and zones, the simulated gateway and the plugin's entry for each
role, over Home Assistant's REST API, as on a test instance — nothing connects anywhere. A second
run makes nothing. The gateway role differs from the starts role only by SmartPI's entry and the
bedroom's algorithm: the vendored SmartPI 0.4.0 does not register with VT 10.6.5 (the bench runs a
later one), and a failed thermostat leaves VT's shared state behind for the next test, so it is
not walked here."""

from __future__ import annotations

import importlib
import json
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from .j4_inprocess import forget_runner_modules
from .test_j4_page import OverWebSocket
from .test_websocket import connect

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

DEVENV = Path(__file__).resolve().parents[2] / "devenv"
CONFIG = {
    "gateway": "configuration",
    "starts": "starts",
    "relay": "relay",
    "entity": "entity",
    "standalone": "standalone",
}


@pytest.fixture
def setup_script(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """The script, loaded from ``devenv/j4`` with its pure siblings; the runner's modules gone
    from sys.modules after, the plugin's kept (``forget_runner_modules``)."""
    monkeypatch.syspath_prepend(str(DEVENV / "j4"))
    before = set(sys.modules)
    yield importlib.import_module("setup_instance")
    forget_runner_modules(before)


async def _rest(hass: HomeAssistant, hass_client: Any) -> Any:
    """The runner's ``rest``. The WebSocket API is set up first, for the page's command: the test
    client starts the web server, whose routes then freeze (Home Assistant 2026.10 refuses a view
    registered after)."""
    assert await async_setup_component(hass, "websocket_api", {})
    assert await async_setup_component(hass, "config", {})
    client = await hass_client()

    async def rest(method: str, path: str, body: dict[str, Any] | None) -> tuple[int, Any]:
        response = await client.request(method, path, json=body)
        try:
            return response.status, await response.json()
        except ValueError:
            return response.status, await response.text()

    return rest


@pytest.mark.parametrize("role", ["starts", "relay", "entity", "standalone"])
async def test_the_setup_script_sets_up_a_role_through_the_real_flows(
    hass: HomeAssistant, hass_client: Any, hass_ws_client: Any, setup_script: Any, role: str
) -> None:
    from custom_components.versatile_thermostat.vtherm_central_api import VersatileThermostatAPI

    # VT's API is a class-wide one, kept from an earlier test's Home Assistant with that test's
    # central configuration: pointed at this one, as VT's own setup does.
    VersatileThermostatAPI.get_vtherm_api(hass)
    config = yaml.safe_load((DEVENV / "config" / f"{CONFIG[role]}.yaml").read_text())
    assert await async_setup_component(
        hass, "input_boolean", {"input_boolean": config["input_boolean"]}
    )
    assert await async_setup_component(hass, "boiler_sim", {"boiler_sim": config["boiler_sim"]})
    # VT and the plugin register their web resources when they load: before the test client
    # starts Home Assistant's web server, which freezes its routes (Home Assistant 2026.10).
    for domain in ("versatile_thermostat", "vtherm_smart_boiler"):
        assert await async_setup_component(hass, domain, {})
    await hass.async_block_till_done()
    rest = await _rest(hass, hass_client)

    async def state(entity_id: str) -> dict[str, Any] | None:
        found = hass.states.get(entity_id)
        return None if found is None else {"state": found.state}

    made = await setup_script.set_up(rest, state, role)
    zones = [f"VT: {zone} (tpi)" for zone in setup_script.ZONES]
    gateway = [] if role == "relay" else ["the simulated gateway"]
    # I28, L53: the floor's circuit on a role whose simulator has one, named among what was made.
    floor = ["Smart Boiler: the mixing circuit"] if role in setup_script.MIXING_ROLES else []
    assert made == ["VT: Central configuration", *zones, *gateway, f"Smart Boiler: {role}", *floor]
    await hass.async_block_till_done()

    vt = {entry.title: entry for entry in hass.config_entries.async_entries("versatile_thermostat")}
    central = vt["Central configuration"]
    helper = setup_script.VT_HELPER
    assert central.data["central_boiler_activation_service"] == f"{helper}/input_boolean.turn_on"
    assert central.data["central_boiler_deactivation_service"] == f"{helper}/input_boolean.turn_off"
    for zone in setup_script.ZONES:
        assert vt[zone].data["used_by_controls_central_boiler"] is True, zone
    bath = vt["zone_bath"].data
    assert bath["window_sensor_entity_id"] == setup_script.BATH_WINDOW
    assert bath["use_window_central_config"] is False  # its own settings, at VT's defaults
    assert (bath["window_delay"], bath["window_off_delay"]) == (30, 30)
    shown = hass.states.get("climate.zone_bath")
    assert shown is not None
    assert shown.attributes["is_window_configured"] is True  # W2 can run (J4, L22)
    (plugin,) = hass.config_entries.async_entries("vtherm_smart_boiler")
    assert helper in json.dumps({**plugin.data, **plugin.options})
    # I14.12: VT's two thresholds as the plugin suggests them, from the entity registry.
    control = plugin.options["control"]
    assert control["vt_device_threshold_entity"].startswith("number.")
    assert control["vt_power_threshold_entity"].startswith("number.")
    # Everything there: nothing made — L53: the floor's circuit read and not doubled.
    assert await setup_script.set_up(rest, state, role) == []
    # I14.12: the curve entered as the Boiler page enters it, once; the relay has none.
    page = OverWebSocket(await connect(hass, hass_ws_client)).ws_cmd
    assert await setup_script.enter_curve(page, role) is (role != "relay")
    await hass.async_block_till_done()
    (plugin,) = hass.config_entries.async_entries("vtherm_smart_boiler")
    if role != "relay":
        assert plugin.options["control"]["curve"] == setup_script.PAGE_CURVE
    assert await setup_script.enter_curve(page, role) is False  # there already


async def test_an_unknown_role_is_refused(setup_script: Any) -> None:
    async def never(*_args: Any) -> Any:
        raise AssertionError("nothing is asked")

    with pytest.raises(ValueError, match="no role"):
        await setup_script.set_up(never, never, "boiler")


async def test_the_setup_script_makes_the_mqtt_entry_on_the_bench_broker(
    hass: HomeAssistant, hass_client: Any, setup_script: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L48: Home Assistant's MQTT entry on the bench's broker (compose.yaml's ``mqtt``),
    through MQTT's real config flow — only the connection to the broker, which runs on the test
    LXC, stood in for. A second run makes nothing."""
    from unittest.mock import AsyncMock

    from homeassistant.components import mqtt
    from homeassistant.components.mqtt import config_flow as mqtt_flow

    tried: list[dict[str, Any]] = []

    def connects(settings: dict[str, Any]) -> bool:
        tried.append(dict(settings))
        return True

    monkeypatch.setattr(mqtt_flow, "try_connection", connects)
    monkeypatch.setattr(mqtt, "async_setup_entry", AsyncMock(return_value=True))
    # MQTT's dependency ``file_upload`` registers a view: set up before the test client starts
    # the web server, whose routes then freeze (Home Assistant 2026.10 refuses it after; ``_rest``).
    assert await async_setup_component(hass, "file_upload", {})
    rest = await _rest(hass, hass_client)
    made = await setup_script.set_up_mqtt(rest)
    assert made == ["MQTT: the broker mqtt:1883"]
    (entry,) = hass.config_entries.async_entries("mqtt")
    assert (entry.data["broker"], entry.data["port"]) == ("mqtt", 1883)
    assert "username" not in entry.data
    assert [(t["broker"], t["port"]) for t in tried] == [("mqtt", 1883)]
    assert await setup_script.set_up_mqtt(rest) == []
