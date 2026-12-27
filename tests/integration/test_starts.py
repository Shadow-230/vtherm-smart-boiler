"""I16.4: frequent starts traced to their trigger (the owner's decision 5 of 2026-12-01) — on the
frequent-starts alarm's attributes, with the journal's evidence as it comes on, and in the
diagnostics: short calls from one room under VT's thresholds name VT's set-up; the burner's own
restarts while VT keeps calling name the restarts."""

# The fixture ``rig`` is imported by name: each parameter of that name is the fixture pytest
# injects, or the rig a test hands on, not a redefinition.
# ruff: noqa: F811

from __future__ import annotations

import json

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.core.journal import Entry, Kind
from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics

from .harness import analyse_now
from .test_control import Rig, rig, start  # noqa: F401  (the rig fixture comes with them)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

KEY = "alarm_frequent_starts"


async def burns(rig: Rig, count: int, *, calls: bool) -> None:
    """``count`` 2-minute burns, one every 4 minutes. ``calls``: VT's call comes a minute before
    each and ends with it — the living room heating at 30 % —; else VT calls all along."""
    zones = rig.zones
    for _ in range(count):
        if calls:
            zones.set("living", hvac_action="heating", on_percent=0.3)
        await rig.advance(60, step=30)
        rig.flame = True
        await rig.advance(120, step=30)
        rig.flame = False
        if calls:
            zones.set("living", hvac_action="idle", on_percent=0.0)
        await rig.advance(60, step=30)


async def judged(rig: Rig) -> None:
    """The analysis classes the starts; the monitor's next run judges the alarm."""
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    await analyse_now(coordinator)
    await coordinator.async_refresh()
    await rig.hass.async_block_till_done()


def raised(rig: Rig) -> Entry:
    assert rig.entry is not None
    found = [
        e
        for e in rig.entry.runtime_data.journal.entries
        if e.kind is Kind.ALARM_ON and e.subject == KEY
    ]
    assert found, "frequent starts not journaled"
    return found[-1]


async def test_short_calls_from_one_room_name_vts_set_up(rig: Rig) -> None:
    """Fifteen 3-minute calls from the living room in an hour, each lighting the burner a minute
    after it came: the alarm names VT's set-up, its attributes the window's starts by trigger;
    the journal's entry keeps the evidence — VT's thresholds as read, its activation delay, the
    room with its answer, its cycle and its minimal activation, every start with its trigger;
    the diagnostics carry the same, the room by its zone only."""
    zones = rig.zones
    zones.configure(
        "living",
        thermostat_type="thermostat_over_switch",
        underlying_entity_ids=["switch.living_heater"],
        device_power=1500.0,
        cycle_min=5,
        minimal_activation_delay=10,
    )
    zones.set("living", hvac_action="idle", on_percent=0.0)
    rig.hass.states.async_set("number.vt_devices", "1")
    rig.hass.states.async_set("number.vt_power", "800", {"unit_of_measurement": "W"})
    await start(
        rig,
        vt_device_threshold_entity="number.vt_devices",
        vt_power_threshold_entity="number.vt_power",
    )
    await rig.advance(600, step=30)
    await burns(rig, 15, calls=True)
    await judged(rig)

    alarm = rig.state("binary_sensor", KEY)
    assert (alarm.state, alarm.attributes["level"], alarm.attributes["window_h"]) == (
        "on",
        "alarm",
        1,
    )
    by_trigger = alarm.attributes["starts_by_trigger"]
    assert by_trigger["call"] >= 13
    assert by_trigger["restart"] == by_trigger["hot_water"] == 0
    assert alarm.attributes["short_calls"] == by_trigger["call"]
    assert alarm.attributes["cause"] == "vt_setup"

    entry = raised(rig)
    assert entry.reasons == ("vt_setup",)  # what it found, shown on its journal line
    why = entry.why
    assert why is not None
    told = {fact.key: fact.value for fact in why.facts}
    assert (told["finding"], told["advice"]) == ("vt_setup", "vt_setup")
    assert (told["vt_devices"], told["vt_power"], told["vt_delay"]) == (1.0, 800.0, 0.0)
    (room,) = why.rows
    assert (room.key, room.label) == (zones.entities["living"], "fake living")
    cells = {fact.key: fact.value for fact in room.facts}
    assert cells["calls"] == cells["alone"] >= 13
    assert cells["demand"] == pytest.approx(30.0)
    assert (cells["answer"], cells["cycle"], cells["min_on"]) == ("yes", 300.0, 10.0)
    triggers = [next(f.value for f in start.facts if f.key == "trigger") for start in why.starts]
    assert len(triggers) >= 13
    assert set(triggers) == {"call"}

    assert rig.entry is not None
    diagnostics = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    assert diagnostics["frequent_starts"]["cause"] == "vt_setup"
    assert diagnostics["frequent_starts"]["split"]["call"] == by_trigger["call"]
    assert diagnostics["why"][KEY]["reasons"] == ["vt_setup"]
    assert diagnostics["analysis"]["starts_by_trigger"]["call"] >= 15
    text = json.dumps(diagnostics)
    assert zones.entities["living"] not in text
    assert "fake living" not in text


async def test_with_zone_boiler_demand_short_calls_do_not_blame_vts_thresholds(rig: Rig) -> None:
    """The same short calls with Zone Boiler Demand set up: VT's thresholds do not decide, so
    neither the alarm, its evidence nor the diagnosis advises raising them, and no room is judged
    by them."""
    MockConfigEntry(domain="vtherm_zone_boiler_demand").add_to_hass(rig.hass)
    rig.zones.set("living", hvac_action="idle", on_percent=0.0)
    rig.hass.states.async_set("number.vt_devices", "2")
    rig.hass.states.async_set("number.vt_power", "800", {"unit_of_measurement": "W"})
    await start(
        rig,
        vt_device_threshold_entity="number.vt_devices",
        vt_power_threshold_entity="number.vt_power",
    )
    await rig.advance(600, step=30)
    await burns(rig, 15, calls=True)
    await judged(rig)

    assert rig.state("binary_sensor", KEY).attributes["cause"] == "vt_calls"
    why = raised(rig).why
    assert why is not None
    told = {fact.key: fact.value for fact in why.facts}
    assert (told["finding"], told["advice"]) == ("vt_calls", "vt_calls")
    assert (told["vt_devices"], told["vt_power"]) == (None, None)
    (room,) = why.rows
    assert {fact.key: fact.value for fact in room.facts}["answer"] == "unknown"
    assert rig.entry is not None
    options = rig.entry.runtime_data.monitor_options()
    assert options.vt_thresholds_decide is False


async def test_the_burners_own_restarts_while_vt_keeps_calling(rig: Rig) -> None:
    """VT calls all along (the living room heating) and the burner lights fifteen times in an
    hour: the burner's own restarts. Without the house's load known, both of their causes are
    named; the evidence keeps the water at the stops, and no room."""
    zones = rig.zones
    zones.set("living", hvac_action="heating", on_percent=0.6)
    await start(rig)
    await rig.advance(600, step=30)
    await burns(rig, 15, calls=False)
    await judged(rig)

    alarm = rig.state("binary_sensor", KEY)
    assert alarm.state == "on"
    assert alarm.attributes["starts_by_trigger"]["restart"] >= 13
    assert alarm.attributes["cause"] == "restarts"
    why = raised(rig).why
    assert why is not None
    told = {fact.key: fact.value for fact in why.facts}
    assert told["finding"] == "restarts"
    assert "stop_flow_over" in told
    assert "vt_devices" not in told
    assert why.rows == ()


async def test_no_starts_look_while_frequent_starts_are_not_raised(rig: Rig) -> None:
    """A few starts: the alarm's I16.4 attributes are there, empty."""
    await start(rig)
    await rig.advance(3600, step=60)  # the flame known for the hour: judged
    await burns(rig, 2, calls=True)
    await judged(rig)
    alarm = rig.state("binary_sensor", KEY)
    assert alarm.state == "off"
    for name in ("window_h", "starts_by_trigger", "short_calls", "cause"):
        assert alarm.attributes[name] is None
    assert rig.entry is not None
    diagnostics = await async_get_config_entry_diagnostics(rig.hass, rig.entry)
    assert diagnostics["frequent_starts"] is None


async def test_the_analysis_takes_vts_activation_delay_as_vt_gives_it(rig: Rig) -> None:
    """VT's activation delay, as VT's settings give it now, goes to the analysis's options: where
    the rooms' call stands in for VT's helper, a start's "shortly before" reaches that far."""
    await start(rig)
    assert rig.entry is not None
    coordinator = rig.entry.runtime_data
    assert coordinator.monitor_options().vt_delay_s == 0.0  # VT's default
    rig.zones.stand_in.entry_infos["central_boiler_activation_delay_sec"] = 120
    assert coordinator.monitor_options().vt_delay_s == 120.0
    assert coordinator.config.monitor.monitor.vt_delay_s is None  # the settings untouched
