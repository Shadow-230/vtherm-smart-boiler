"""I14.15: the boiler stops once the rooms are warm — told on a monitor-only entry: the time since
the boiler last stopped, the rooms that keep calling while it never stops, and how much of the
day some room was active. I20.1: a stop is the boiler resting — nothing asking for heat (here
the CH setpoint no warmer than the rooms' targets) for longer than one room-control period."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.journal import Kind
from custom_components.vtherm_smart_boiler.core.signals import Signal
from custom_components.vtherm_smart_boiler.diagnostics import async_get_config_entry_diagnostics

from .harness import FakeBoiler, FakeZones
from .test_long_run import SIGNALS, rooms, set_up

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

STEP = 300.0  # a look every five minutes
ASKING = 45.0  # a CH setpoint above the rooms' 21 °C: the boiler asked for heat
NOT_ASKING = 10.0  # no warmer than the rooms' targets: nothing asks for heat


def state(hass: HomeAssistant, platform: str, suffix: str) -> Any:
    found = [s for s in hass.states.async_all(platform) if s.entity_id.endswith(suffix)]
    assert len(found) == 1, suffix
    return found[0]


async def look(
    hass: HomeAssistant,
    entry: Any,
    freezer: Any,
    boiler: FakeBoiler,
    zones: FakeZones,
    hours: float,
    flame: bool,
    living: float,
    setpoint: float = ASKING,
) -> None:
    """``hours`` of the flame and the CH setpoint as given, the living room at ``living``
    (setpoint 21 °C, its valve fully open while short), the bedroom at its setpoint; a look every
    five minutes."""
    for _ in range(round(hours * 3600 / STEP)):
        rooms(zones, living, 21.0, living_valve=100 if living < 21.0 else 30)
        boiler.set(Signal.FLAME, flame)
        boiler.set(Signal.CH_SETPOINT, setpoint)
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        freezer.tick(STEP)


async def test_the_boiler_that_never_stops_and_the_room_that_keeps_calling(
    hass: HomeAssistant, zones: FakeZones, freezer: Any
) -> None:
    """The boiler rested for an hour — nothing asking for heat —, then burnt 7 h without a stop
    with the living room short all along: "since the boiler last stopped" counts the run, and
    after 6 h "rooms keep calling" names the living room — the bedroom, at its setpoint with its
    valve part open, is not calling. The room warm and the boiler resting: it goes off, and the
    count is 0."""
    zones.add("living")
    zones.add("bedroom")
    rooms(zones, 19.0, 21.0)
    boiler = FakeBoiler(hass, SIGNALS)
    boiler.set_many(
        {Signal.FLAME: False, Signal.FLOW: 45.0, Signal.CH_SETPOINT: 45.0, Signal.MODULATION: 30}
    )
    entry = await set_up(hass, boiler, zones)
    await look(hass, entry, freezer, boiler, zones, 1.0, False, 19.0, NOT_ASKING)
    await look(hass, entry, freezer, boiler, zones, 5.0, True, 19.0)
    since = state(hass, "sensor", "since_the_boiler_last_stopped")
    assert float(since.state) == pytest.approx(5.0, abs=0.2)
    assert since.attributes["stopped_now"] is False
    calling = state(hass, "binary_sensor", "rooms_keep_calling")
    assert calling.state == "off"
    await look(hass, entry, freezer, boiler, zones, 2.0, True, 19.0)
    calling = state(hass, "binary_sensor", "rooms_keep_calling")
    assert calling.state == "on"
    assert calling.attributes["zones"] == [zones.entities["living"]]
    share = state(hass, "sensor", "rooms_active_24_h")
    assert float(share.state) > 0.0
    # I16.2: the event journaled as it came on, with its evidence: the room, its deficit and
    # demand and since when it called, the run, the water; the diagnostics carry it.
    (raised,) = [
        e
        for e in entry.runtime_data.journal.entries
        if e.kind is Kind.ALARM_ON and e.subject == "rooms_keep_calling"
    ]
    assert raised.why is not None
    found = {f.key: f.value for f in raised.why.facts}
    assert found["run_length"] == pytest.approx(6 * 3600, abs=STEP)
    assert (found["flow"], found["setpoint"]) == (45.0, 45.0)
    (row,) = raised.why.rows
    assert (row.key, row.label) == (zones.entities["living"], "fake living")
    cells = {f.key: f.value for f in row.facts}
    assert (cells["deficit"], cells["demand"]) == (2.0, 100.0)
    assert cells["since"] is not None
    assert cells["since"] <= raised.at - 7 * 3600 + STEP  # calling since before the run
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert "rooms_keep_calling" in diagnostics["why"]
    await look(hass, entry, freezer, boiler, zones, 1.0, False, 21.5, NOT_ASKING)
    assert float(state(hass, "sensor", "since_the_boiler_last_stopped").state) == 0.0
    assert state(hass, "binary_sensor", "rooms_keep_calling").state == "off"
    told = [e for e in entry.runtime_data.journal.entries if e.subject == "rooms_keep_calling"]
    assert told[-1].kind is Kind.ALARM_OFF


async def test_a_stop_is_a_rest_longer_than_the_rooms_cycle(
    hass: HomeAssistant, zones: FakeZones, freezer: Any
) -> None:
    """I20.1, as the coordinator wires it: the rest that makes a stop is the longest of VT's
    longest cycle (30 min here), 10 min and the boiler's anti-cycling time (15 min here). An
    hour's flame-off while the call stands is no stop — the boiler cycling, named apart as heat
    not drawn, longer than the anti-cycling time; a 25-min rest is no stop either, within one VT
    cycle; a 35-min rest is."""
    zones.add("living")
    zones.add("bedroom")
    zones.configure("living", cycle_min=30)
    rooms(zones, 19.0, 21.0)
    boiler = FakeBoiler(hass, SIGNALS)
    boiler.set_many(
        {Signal.FLAME: True, Signal.FLOW: 45.0, Signal.CH_SETPOINT: ASKING, Signal.MODULATION: 30}
    )
    options = {
        "signals": boiler.mapping(),
        "zones": [{"entity_id": entity} for entity in zones.entities.values()],
        "boiler": {"anti_cycling_min": 15.0},
    }
    entry = MockConfigEntry(domain=DOMAIN, title="Boiler", data={}, options=options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await look(hass, entry, freezer, boiler, zones, 2.0, True, 19.0)
    await look(hass, entry, freezer, boiler, zones, 1.0, False, 19.0)  # under the call
    await look(hass, entry, freezer, boiler, zones, 1.0, True, 19.0)
    since = state(hass, "sensor", "since_the_boiler_last_stopped")
    assert float(since.state) == pytest.approx(4.0, abs=0.2)
    assert since.attributes["heat_not_drawn"] == 1
    assert since.attributes["heat_not_drawn_longest_min"] == pytest.approx(60, abs=5)
    await look(hass, entry, freezer, boiler, zones, 25 / 60, False, 19.0, NOT_ASKING)
    await look(hass, entry, freezer, boiler, zones, 1.0, True, 19.0)
    assert float(state(hass, "sensor", "since_the_boiler_last_stopped").state) > 5.0
    await look(hass, entry, freezer, boiler, zones, 35 / 60, False, 19.0, NOT_ASKING)
    await look(hass, entry, freezer, boiler, zones, 1.0, True, 19.0)
    since = state(hass, "sensor", "since_the_boiler_last_stopped")
    assert float(since.state) == pytest.approx(1.0, abs=0.1)
    assert since.attributes["at_least"] is False
    assert since.attributes["heat_not_drawn"] == 0


async def test_without_a_flame_the_figures_are_not_created(
    hass: HomeAssistant, zones: FakeZones
) -> None:
    """The flame not mapped: no "since the boiler last stopped", no "rooms keep calling" (the
    missing-data rule, Y4); the rooms' share stays, unknown without rooms' data."""
    boiler = FakeBoiler(hass, (Signal.FLOW,))
    boiler.set(Signal.FLOW, 40.0)
    await set_up(hass, boiler, zones)
    assert not [s for s in hass.states.async_all() if "boiler_last_stopped" in s.entity_id]
    assert not [s for s in hass.states.async_all() if "rooms_keep_calling" in s.entity_id]
    assert state(hass, "sensor", "rooms_active_24_h").state == "unknown"
