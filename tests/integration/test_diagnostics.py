"""Diagnostics download: complete enough to help, and without entity IDs."""

from __future__ import annotations

import json
from importlib.metadata import version
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics

from .harness import WEATHER_ENTITY, FakeBoiler, FakeForecasts, FakeZones, analyse_now

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def test_diagnostics_are_redacted(
    hass: HomeAssistant, zones: FakeZones, forecasts: FakeForecasts
) -> None:
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW, Signal.PRESSURE))
    boiler.set_many({Signal.FLAME: True, Signal.FLOW: 45.0, Signal.PRESSURE: 1.5})
    living = zones.add("living", hvac_action="heating", valve_open_percent=40)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        options={
            "signals": boiler.mapping(),
            "weather": WEATHER_ENTITY,
            "parameters": {"boiler_min_power": 4.0},
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)  # the first analysis
    await analyse_now(entry.runtime_data)
    result = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(result)
    for entity in (*boiler.mapping().values(), living, WEATHER_ENTITY):
        assert entity not in text
    (zone,) = result["zones"].values()
    # I12.7: the zone as its thermostat gave it — started, its duty and valve from VT's power
    # hook; nothing VT's climate alone showed.
    assert zone["state"]["started"] is True
    assert zone["state"]["valve_open"] == pytest.approx(0.4)
    for gone in ("devices_active", "power", "mean_power", "shedding", "ready", "reported"):
        assert gone not in zone["state"], gone
    # I12.11: the rooms, and the thermostats VT hands over that its central boiler does not
    # count; VT's central mode is not read.
    assert result["rooms"] == [zone["state"]["zone_id"]]
    # I14.19: the history's size, each series and in all.
    samples = result["history_samples"]
    assert samples["total"] >= sum(v for k, v in samples.items() if k not in ("total", "rooms"))
    # What the start-up read: here no recorder, so no copy either.
    assert result["history_start"]["copy_used"] is False
    assert result["history_start"]["copy_not_used_because"] == "no recorder"
    assert result["thermostats_not_counted"] == [zones.stand_in.entity_id]
    assert "central_mode" not in result
    assert "zones_through_vtherm_api" not in result
    assert result["options"]["signals"]["flame"].startswith("entity_")
    assert result["signals"]["flow"]["status"] == "ok"
    assert result["parameters"]["boiler_min_power"]["effective"] == 4.0
    # The installed one: the pinned version, or the newest in the early warnings.
    assert result["capabilities"]["vtherm_api_version"] == version("vtherm_api")
    assert result["analysis"]["diagnosis"] == "not_enough_data"  # I15.3: the verdict went
    assert result["analysis"]["days_under_control"] == 0
    assert isinstance(result["analysis"]["burn_split_guessed"], bool)
    # I20.2: the burner's breaks by cause and outdoor band — the flame on all along, none.
    breaks = result["analysis"]["breaks"]
    assert (breaks["lead"], breaks["cycling_above"], breaks["rooms"]) == (None, 0, 0)
    assert breaks["cycling_rooms_short"] == 0
    assert all(
        band["rest"] == band["cycling_rooms_short"] == band["cycling_at_setpoint"] == 0
        for band in breaks["bands"]
    )
    assert len(result["zones"]) == 1
    assert result["forecasts"]["snapshots"] >= 1
    assert result["zones_call"] is None  # I16.3: monitoring only — no thresholds, no helper


async def test_diagnostics_before_the_first_analysis_leave_its_summary_out(
    hass: HomeAssistant, zones: FakeZones, monkeypatch: pytest.MonkeyPatch
) -> None:
    """While the first analysis has not run — the recorder still being read — the diagnostics
    give no analysis summary rather than an empty or invented one; once it has run, its summary
    is there. (Before Z1 this was reached only when a test's timing happened to allow it.)"""
    import asyncio

    from custom_components.vtherm_smart_boiler import coordinator as coordinator_module

    release = asyncio.Event()

    async def slow_backfill(self: Any, now: float) -> None:
        await release.wait()

    monkeypatch.setattr(coordinator_module.SmartBoilerCoordinator, "_async_backfill", slow_backfill)
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: True, Signal.FLOW: 45.0})
    living = zones.add("living", hvac_action="heating", valve_open_percent=40)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        options={"signals": boiler.mapping(), "zones": [{"entity_id": living}]},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data.analysis is None
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["analysis"] is None
    release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["analysis"]["diagnosis"] == "not_enough_data"


async def test_the_control_section_keeps_what_is_not_personal(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """P69: service names and versions are not personal and stay readable; entity IDs and the
    gateway's identifiers do not."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: True, Signal.FLOW: 45.0})
    living = zones.add("living", hvac_action="heating", valve_open_percent=40)
    zones.configure(
        "living",
        thermostat_type="thermostat_over_switch",
        underlying_entity_ids=["switch.living_a", "switch.living_b"],
    )
    hass.states.async_set("sensor.gw_control_setpoint", "40", {"unit_of_measurement": "°C"})
    hass.states.async_set("number.vt_devices", "2")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        options={
            "signals": boiler.mapping(),
            "boiler": {"class": "flow_setpoint", "dhw": "combi"},
            "zones": [{"entity_id": living}],
            "control": {
                "write_path": "opentherm_gw",
                "gateway_id": "gw-in-the-cellar",
                "confirmed_entity": "sensor.gw_control_setpoint",
                "topology": "gateway_with_thermostat",
                "curve": {"design_outdoor": -15, "design_flow": 55},
                "vt_device_threshold_entity": "number.vt_devices",
            },
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    result = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(result)
    control = result["control"]
    assert control["enabled"] is False
    assert "opentherm_gw.set_control_setpoint" in control["allowed_services"]
    assert control["status"]["configured"] is True
    # W31.2: the kinds of device that call, per circuit, are in the dump as pairs (here none:
    # control is not switched on, so no call is shown); the room is not named beside them.
    assert "calling_emitters" in control["status"]
    pairs = control["status"]["calling_emitters"]
    assert all(
        isinstance(pair, tuple | list) and len(pair) == 2 and isinstance(pair[0], str)
        for pair in pairs
    )
    assert [circuit for circuit, _ in pairs] == list(control["status"]["calling_circuits"])
    assert "controlling" in control["stored"]
    assert "gw-in-the-cellar" not in text
    assert "sensor.gw_control_setpoint" not in text
    assert living not in text
    # I16.3: VT's thresholds as read, and each room's answer by a placeholder — two switches VT
    # spreads over the cycle reach a device threshold of 2 only above 50 % (strictly: "above");
    # the power threshold not picked is not judged.
    called = result["zones_call"]
    assert called["thresholds"] == {"devices": 2, "power_w": None}
    assert called["activation_delay_s"] == 0.0  # VT's own, left out of each wait
    (zone,) = called["zones"].values()
    assert (zone["call"]["answer"], zone["call"]["decided_by"]) == ("above", "devices")
    assert zone["call"]["from_demand"] == pytest.approx(0.5)
    assert zone["call"]["partial"] is True
    assert zone["call"]["power"]["answer"] == "unknown"
    assert zone["day"] is None  # no helper picked: VT's call is not known
    assert "number.vt_devices" not in text


async def test_diagnostics_redact_an_entity_that_is_away(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """T-50 (P-30): the options name ``sensor.gone`` — in no state and not in the registry. The
    entry's options are a read-only mapping, not a dict: the entity named there is redacted
    all the same, wherever it appears."""
    from types import MappingProxyType

    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 40.0})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        options={
            "signals": boiler.mapping() | {"pressure": "sensor.gone"},
            "zones": [{"entity_id": zones.add("living")}],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert isinstance(entry.options, MappingProxyType)
    assert hass.states.get("sensor.gone") is None
    result = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(result)
    assert "sensor.gone" not in text
    assert result["options"]["signals"]["pressure"].startswith("entity_")


async def test_diagnostics_list_the_settings_saves_with_what_they_changed_redacted(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """I22.19: each settings save the journal keeps, with each field before → after — an
    entity as a placeholder, also one renamed since (its old ID in no state, no registry, no
    option); the gateway's identifier hidden; the MQTT top topic and node never there."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 40.0})
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", options={"signals": boiler.mapping()})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    journal = entry.runtime_data.journal
    before = {
        "signals": {"flow": "sensor.flow_renamed_since"},
        "control": {"gateway_id": "my_gateway", "hard_min": 25.0},
        "boiler": {"mqtt_top": "HOME_GW", "mqtt_node": "node-aa-bb"},
    }
    after = {
        "signals": {"flow": boiler.mapping()["flow"]},
        "control": {"gateway_id": "other_gateway", "hard_min": 30.0},
        "boiler": {"mqtt_top": "HOME_GW2", "mqtt_node": "node-cc"},
    }
    journal.settings_saved(["signals", "control", "boiler"], before, after)
    result = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(result)
    for secret in ("sensor.flow_renamed_since", boiler.mapping()["flow"], "my_gateway"):
        assert secret not in text, secret
    for secret in ("other_gateway", "HOME_GW", "node-aa-bb", "node-cc"):
        assert secret not in text, secret
    (save,) = result["settings_saves"]
    found = {change["field"]: change for change in save["changes"]}
    assert found["signals.flow"]["before"].startswith("entity_")
    assert found["signals.flow"]["after"].startswith("entity_")
    assert found["control.gateway_id"]["after"] == "**redacted**"
    assert found["control.hard_min"] | {} == {
        "field": "control.hard_min",
        "before": 25.0,
        "after": 30.0,
        "unit": "°C",
        "redacted": False,
    }
    assert found["boiler.mqtt_top"]["redacted"] is True
    assert found["boiler.mqtt_top"]["before"] is None


async def test_diagnostics_work_for_an_entry_in_setup_error(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Review question 20: an entry whose setup failed has no runtime data — its diagnostics
    give the redacted options, the entry's state, and the control state read from its store,
    redacted too (an owed hand-back is what the user most needs to see)."""
    from homeassistant.config_entries import ConfigEntryState

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        options={
            "signals": {"flame": "binary_sensor.boiler_flame"},
            "boiler": {"class": "no such class"},  # cannot be read: the setup fails
        },
    )
    entry.add_to_hass(hass)
    key = f"{DOMAIN}.{entry.entry_id}.control"
    stored = {
        "controlling": True,
        "hand_back_pending": True,
        "taken_with": {"setpoint_entity": "number.boiler_setpoint_gone"},
        "resuming": {"climate.room_gone": 1000.0},  # a zone keyed by its ID
    }
    hass_storage[key] = {"version": 1, "key": key, "data": stored}
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert not hasattr(entry, "runtime_data")
    result = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(result)
    assert result["state"] == "setup_error"
    assert result["options"]["boiler"] == {"class": "no such class"}
    assert result["options"]["signals"]["flame"].startswith("entity_")
    assert result["control_state"]["controlling"] is True
    assert result["control_state"]["hand_back_pending"] is True
    assert "binary_sensor.boiler_flame" not in text
    assert "number.boiler_setpoint_gone" not in text
    assert "climate.room_gone" not in text


async def test_diagnostics_of_an_entry_never_set_up_read_nothing_owed(
    hass: HomeAssistant,
) -> None:
    """Negative: without runtime data and without any store, the diagnostics still answer —
    nothing stored, nothing owed."""
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", options={"signals": {}})
    entry.add_to_hass(hass)
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["state"] == "not_loaded"
    assert result["control_state"] == {}
    assert result["control_readable"] is False


async def test_diagnostics_answer_when_the_stored_control_state_cannot_be_read(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Question 20, negative: reading the store fails — the diagnostics still answer, with the
    redacted options and the entry's state, and say the control state could not be read."""
    from custom_components.vtherm_smart_boiler import diagnostics

    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", options={"signals": {"flame": "binary_sensor.flame"}}
    )
    entry.add_to_hass(hass)

    async def broken(*_args: object, **_kwargs: object) -> None:
        raise OSError("the disk failed")

    monkeypatch.setattr(diagnostics, "async_read_control_state", broken)
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["control_state"] == {}
    assert result["control_readable"] is False
    assert result["state"] == "not_loaded"
    assert "binary_sensor.flame" not in json.dumps(result)


async def test_diagnostics_say_when_no_feature_manager_was_registered(hass: HomeAssistant) -> None:
    from custom_components.vtherm_smart_boiler.diagnostics import _feature_manager

    assert _feature_manager(hass) == {"state": None}


# --- the day's one rewrite (I17.4, after J4's O2) ----------------------------------------------

HOUR_S = 3600.0
DAY_S = 24 * HOUR_S


def _at(t: float) -> str:
    return dt_util.utc_from_timestamp(t).isoformat()


@pytest.mark.parametrize("hours_ago", [2.0, 25.0], ids=["spent", "a_day_old"])
async def test_diagnostics_show_the_days_one_rewrite(
    hass: HomeAssistant, hass_storage: dict[str, Any], zones: FakeZones, hours_ago: float
) -> None:
    """After another controller a guard writes again once a day (decision 6), kept across
    sessions and restarts — J4's D5 after D4 met a rewrite D4 had spent, and nothing showed it.
    The diagnostics show, per guard that keeps one, when it was used, from when the next is
    allowed and whether it is spent now; a guard without one shows none. Read only."""
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: True, Signal.FLOW: 45.0})
    living = zones.add("living", hvac_action="heating", valve_open_percent=40)
    hass.states.async_set("sensor.gw_control_setpoint", "40", {"unit_of_measurement": "°C"})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        options={
            "signals": boiler.mapping(),
            "boiler": {"class": "flow_setpoint", "dhw": "combi"},
            "zones": [{"entity_id": living}],
            "control": {
                "write_path": "opentherm_gw",
                "gateway_id": "sim",
                "confirmed_entity": "sensor.gw_control_setpoint",
                "topology": "gateway_with_thermostat",
                "curve": {"design_outdoor": -15, "design_flow": 55},
            },
        },
    )
    entry.add_to_hass(hass)
    used = dt_util.utcnow().timestamp() - hours_ago * HOUR_S
    key = f"{DOMAIN}.{entry.entry_id}.control"
    hass_storage[key] = {"version": 1, "key": key, "data": {"rewritten_at": used}}
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["control"]["rewrites"] == {
        "setpoint": {
            "used_at": _at(used),
            "next_allowed_from": _at(used + DAY_S),
            "spent": hours_ago < 24.0,
        },
        "heating": None,
        "relay": None,
    }


async def test_diagnostics_show_the_rewrites_a_store_holds_when_not_running(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """An entry whose setup failed: the rewrites read from its control store, the heating
    switch's and the relay's too; one that cannot be read shows none."""
    from homeassistant.config_entries import ConfigEntryState

    entry = MockConfigEntry(
        domain=DOMAIN, title="Boiler", options={"boiler": {"class": "no such class"}}
    )
    entry.add_to_hass(hass)
    now = dt_util.utcnow().timestamp()
    key = f"{DOMAIN}.{entry.entry_id}.control"
    stored = {
        "rewritten_at": "yesterday",
        "heating_rewritten_at": now - HOUR_S,
        "relay_rewritten_at": now - 2 * DAY_S,
    }
    hass_storage[key] = {"version": 1, "key": key, "data": stored}
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["rewrites"] == {
        "setpoint": None,
        "heating": {
            "used_at": _at(now - HOUR_S),
            "next_allowed_from": _at(now - HOUR_S + DAY_S),
            "spent": True,
        },
        "relay": {
            "used_at": _at(now - 2 * DAY_S),
            "next_allowed_from": _at(now - DAY_S),
            "spent": False,
        },
    }
