"""J4's outdoor cut-off scenarios OC1 to OC5 (``devenv/j4/cutoff.py``, W33) in sequence, each
between the runner's own resets, as written, on the runner's ``HA`` in-process
(``j4_inprocess.py``) with the simulator's gateway and its OpenTherm thermostat, as on instance 1
— nothing connects anywhere. VT's central mode is a stand-in here: its "Frost protection" sets
every room's target to VT's frost preset (7 °C, VT's lowest by default), as VT's own does.

The scenarios pass on the plugin; OC1 fails where the plugin heats above the threshold, and OC5
where the weather entity decides at once for a sensor without a reading (W33-D16)."""

# The fixtures ``rig`` and ``runner`` are imported by name: each test's parameter of that name is
# the fixture pytest injects, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import sys
from typing import Any

import pytest
from homeassistant.core import ServiceCall

from .harness import VT_HELPER
from .j4_inprocess import Runs, failed, in_sequence, passed, runner  # noqa: F401
from .test_acceptance import Rig, rig, start  # noqa: F401

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

SCENARIOS = ("OC1", "OC2", "OC3", "OC4", "OC5")
CENTRAL_MODE = "select.central_configuration_central_mode"
FROST_PRESET = 7.0  # VT's frost preset by default: its lowest temperature
# Every module that registers scenarios, loaded beside the cut-off's.
OTHER_MODULES = (
    "paths",
    "rooms",
    "tank",
    "mixing",
    "upgrade",
    "vt_boiler",
    "corrections",
    "device_files",
    "ems_esp_mqtt",
    "sidebar",
    "vt_dashboard",
)


async def instance_1(rig: Rig) -> None:
    """Instance 1's gateway with its OpenTherm thermostat, and VT's central mode as a stand-in
    select whose "Frost protection" puts every room's target at the frost preset."""
    await start(rig, sim={"wall_thermostat": "opentherm"}, entry_options={"level": "advanced"})
    targets = list(rig.sim.plant.targets)

    async def select_option(call: ServiceCall) -> None:
        option = str(call.data["option"])
        rig.hass.states.async_set(CENTRAL_MODE, option)
        frost = option == "Frost protection"
        rig.sim.plant.targets[:] = [FROST_PRESET if frost else t for t in targets]
        rig.mirror_zones()

    rig.hass.services.async_register("select", "select_option", select_option)
    rig.hass.states.async_set(CENTRAL_MODE, "Auto")


async def _run(
    sids: tuple[str, ...],
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    clients: tuple[Any, Any],
    admin: tuple[Any, Any],
) -> Runs:
    cutoff = runner("cutoff")
    monkeypatch.setattr(cutoff, "HELPER", VT_HELPER)  # the harness's VT central boiler
    _ha, done = await in_sequence(
        sids,
        rig,
        runner,
        monkeypatch,
        clients,
        admin,
        started=instance_1,
        modules=("run", "cutoff"),
    )
    return done


async def test_the_cutoff_scenarios_pass_on_the_plugin(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    done = await _run(
        SCENARIOS,
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    for sid in SCENARIOS:
        passed(done, sid)
    oc2 = [n for n in done["OC2"][1].notes if n.startswith("ok")]
    assert any("VT's frost call for a room at 4 °C: no heat" in n for n in oc2)
    assert any("after the restart: no heat" in n for n in oc2)
    oc4 = [n for n in done["OC4"][1].notes if n.startswith("ok")]
    assert any("no_live_reading on" in n for n in oc4)
    # The instance as it was: the option at its defaults, the signals and the outdoor back.
    assert rig.entry is not None
    control = rig.entry.options["control"]
    kept = {key: control.get(key) for key in ("outdoor_cutoff_temperature", "outdoor_cutoff_band")}
    assert kept in (
        {"outdoor_cutoff_temperature": None, "outdoor_cutoff_band": None},
        {"outdoor_cutoff_temperature": 20.0, "outdoor_cutoff_band": 1.0},
    )
    assert control.get("outdoor_cutoff") in (None, True)
    assert not rig.sim.failed
    assert rig.sim.outdoor == 3.0


async def test_oc1_fails_where_the_plugin_heats_above_the_threshold(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    from custom_components.vtherm_smart_boiler.core import controller
    from custom_components.vtherm_smart_boiler.core.outdoor_cutoff import CutoffState

    monkeypatch.setattr(controller, "follow_cutoff", lambda *_args, **_kwargs: CutoffState())
    done = await _run(
        ("OC1",),
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    fails = failed(done, "OC1")
    assert fails, done["OC1"][1].notes
    assert fails[0].startswith("at 25 °C the cut-off holds heating off"), fails


async def test_oc5_fails_where_the_weather_entity_decides_at_once(
    rig: Rig,
    runner: Any,
    monkeypatch: pytest.MonkeyPatch,
    hass_client_no_auth: Any,
    hass_ws_client: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    from dataclasses import replace

    from custom_components.vtherm_smart_boiler import config as plugin_config

    # The curve's hour and the cut-off's stand-in hour are one value, ``outdoor_hold_s`` of the
    # control config the plugin parses from the options: made 0, the weather entity stands in
    # (and is compared) at once.
    parsed_control = plugin_config.parse_control

    def no_hour(*args: Any, **kwargs: Any) -> Any:
        parsed = parsed_control(*args, **kwargs)
        control = replace(parsed.loop.control, outdoor_hold_s=0.0)
        return replace(parsed, loop=replace(parsed.loop, control=control))

    monkeypatch.setattr(plugin_config, "parse_control", no_hour)
    done = await _run(
        ("OC5",),
        rig,
        runner,
        monkeypatch,
        (hass_client_no_auth, hass_ws_client),
        (hass_admin_user, hass_admin_credential),
    )
    fails = failed(done, "OC5")
    assert "the weather entity standing in at 17.5 °C" in fails, done["OC5"][1].notes


def test_the_scenarios_hold_the_plugins_values(runner: Any) -> None:
    """The option's keys, defaults and refusal as the plugin has them; the scenario's outdoor
    values on the sides of the band they test; the simulator's weather bias."""
    from custom_components.boiler_sim.weather import BIAS_K

    from custom_components.vtherm_smart_boiler.config_flow import CUTOFF_ERRORS
    from custom_components.vtherm_smart_boiler.control_config import CUTOFF_DEFAULTS
    from custom_components.vtherm_smart_boiler.core.outdoor_cutoff import (
        CutoffProblem,
        cutoff_problem,
    )

    cutoff = runner("cutoff")
    assert cutoff.DEFAULTS == dict(CUTOFF_DEFAULTS)
    assert CUTOFF_ERRORS[CutoffProblem.FLOOR] == (cutoff.BAND, cutoff.FLOOR_ERROR)
    refused = cutoff.REFUSED
    assert cutoff_problem(refused[cutoff.THRESHOLD], refused[cutoff.BAND]) is CutoffProblem.FLOOR
    threshold, band = cutoff.DEFAULTS[cutoff.THRESHOLD], cutoff.DEFAULTS[cutoff.BAND]
    assert cutoff.WARM > threshold
    assert threshold - band < cutoff.IN_BAND <= threshold
    assert cutoff.BELOW_BAND <= threshold - band
    assert cutoff.STAND_IN + cutoff.WEATHER_BIAS <= threshold - band  # compared, it releases
    assert cutoff.WEATHER_BIAS == BIAS_K


def test_the_cutoff_scenarios_are_registered_for_the_gateway_beside_every_other(
    runner: Any,
) -> None:
    for name in OTHER_MODULES:
        runner(name)
    cutoff = runner("cutoff")  # its own check raises on a name taken twice
    run = sys.modules["run"]
    for sid in SCENARIOS:
        assert run.SCENARIOS[sid] is getattr(cutoff, sid)
        assert run.scenario_roles(sid) == {"gateway"}
