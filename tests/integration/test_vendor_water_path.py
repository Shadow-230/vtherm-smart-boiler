"""W62 with VT itself (the pinned 13.0.2): the way for the water the plugin reads is the opening
VT really sends to the valve — the valve entity's own state — not the share its power hook tells.

VT turns its share into the opening it writes by the valve's own settings, after the hook's value
is fixed (``plan-0.3.md``, W62): a minimum opening raises the opening above a small share, a
maximum closing keeps a floor under it, an opening threshold holds back a small share — and VT
sends nothing while its own command does not change, so a valve never written stays where it was.
Both kinds of valve — an ``over_valve``, and an ``over_climate`` whose valve VT regulates
(``auto_regulation_valve``) over a ``generic_thermostat`` climate with an opening and a closing
entity — and a real ``over_switch`` on an ``input_boolean``. ``input_number`` 0 to 100 stands for
the valve; VT's auto-regulation threshold and period are 0, so its share reaches the valve at
once.

The numbers in ``CASES`` were measured with VT 13.0.2 (2026-12-28); in the early warnings, where
the newest VT runs, only the relation — the plugin reads what the entity says — is asserted.
"""

from __future__ import annotations

import os
from typing import Any

import pytest
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vtherm_smart_boiler.const import DOMAIN
from custom_components.vtherm_smart_boiler.core.alarms import AlarmKind
from custom_components.vtherm_smart_boiler.core.readings import ZONE_OPEN
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .conftest import requires_vendor
from .harness import BOILER_ENTITIES, FakeBoiler
from .test_vendor import LIVING, OFFICE, heat_to, later, setup, vt_thermostat

pytestmark = [requires_vendor, pytest.mark.usefixtures("enable_custom_integrations")]

PINNED = os.environ.get("VENDOR_VERSIONS_PINNED", "1") != "0"
CELSIUS = {"unit_of_measurement": "°C", "device_class": "temperature"}
NUMBER = {"min": 0, "max": 100, "step": 1, "initial": 0}
VALVE = "input_number.living_radiator"  # the over_valve's valve
OPENING, CLOSING = "input_number.office_opening", "input_number.office_closing"
PUMP = BOILER_ENTITIES[Signal.PUMP_RUNNING]
KINDS = ["over_valve", "over_climate_valve"]

# The settings under test, by VT's own constants' names (resolved with VT's ``const`` at use).
MIN_OPENING = "CONF_MIN_OPENING_DEGREES"
MAX_CLOSING = "CONF_MAX_CLOSING_DEGREE"
THRESHOLD = "CONF_OPENING_THRESHOLD_DEGREE"

# (what, VT's settings, the room, the target, VT's share, the valve's opening in percent).
CASES = [
    ("plain", {}, 19.0, 19.5, 0.29, 29),
    ("minimum_opening", {MIN_OPENING: "15"}, 19.0, 18.6, 0.02, 17),
    ("opening_threshold", {THRESHOLD: 10}, 19.0, 18.8, 0.08, 0),
    ("no_demand", {}, 21.0, 19.0, 0.0, 0),
]


def settings_of(changes: dict[str, Any]) -> dict[str, Any]:
    """VT's constants named in ``changes`` turned into the keys of an entry's data."""
    from custom_components.versatile_thermostat import const as vt

    return {getattr(vt, name): value for name, value in changes.items()}


def climate_valve_zone(**changes: Any) -> MockConfigEntry:
    """A VT over_climate thermostat whose valve VT regulates, over a climate of its own with an
    opening and a closing entity, counted by VT's central boiler: a room of the plugin's."""
    from custom_components.versatile_thermostat import const as vt

    return MockConfigEntry(
        version=vt.CONFIG_VERSION,
        minor_version=vt.CONFIG_MINOR_VERSION,
        domain=vt.DOMAIN,
        title="Office",
        unique_id="office",
        data={
            vt.CONF_THERMOSTAT_TYPE: vt.CONF_THERMOSTAT_CLIMATE,
            vt.CONF_NAME: "Office",
            vt.CONF_TEMP_SENSOR: "sensor.office_temperature",
            vt.CONF_EXTERNAL_TEMP_SENSOR: "sensor.outdoor_temperature",
            vt.CONF_CYCLE_MIN: 5,
            vt.CONF_TEMP_MIN: 7.0,
            vt.CONF_TEMP_MAX: 30.0,
            vt.CONF_STEP_TEMPERATURE: 0.1,
            vt.CONF_UNDERLYING_LIST: ["climate.office_trv"],
            vt.CONF_AC_MODE: False,
            vt.CONF_USED_BY_CENTRAL_BOILER: True,
            vt.CONF_AUTO_REGULATION_MODE: vt.CONF_AUTO_REGULATION_VALVE,
            vt.CONF_OPENING_DEGREE_LIST: [OPENING],
            vt.CONF_CLOSING_DEGREE_LIST: [CLOSING],
            vt.CONF_AUTO_REGULATION_DTEMP: 0,
            vt.CONF_AUTO_REGULATION_PERIOD_MIN: 0,
            vt.CONF_PROP_FUNCTION: vt.PROPORTIONAL_FUNCTION_TPI,
            vt.CONF_TPI_COEF_INT: 0.3,
            vt.CONF_TPI_COEF_EXT: 0.01,
            vt.CONF_MINIMAL_ACTIVATION_DELAY: 10,
            vt.CONF_MINIMAL_DEACTIVATION_DELAY: 0,
            vt.CONF_SAFETY_DELAY_MIN: 5,
            vt.CONF_SAFETY_MIN_ON_PERCENT: 0.4,
            vt.CONF_SAFETY_DEFAULT_ON_PERCENT: 0.3,
        }
        | changes,
    )


def valve_zone(kind: str, **changes: Any) -> MockConfigEntry:
    from custom_components.versatile_thermostat import const as vt

    if kind == "over_climate_valve":
        return climate_valve_zone(**changes)
    return vt_thermostat(
        current=True,
        **{
            vt.CONF_THERMOSTAT_TYPE: vt.CONF_THERMOSTAT_VALVE,
            vt.CONF_UNDERLYING_LIST: [VALVE],
            vt.CONF_AUTO_REGULATION_DTEMP: 0,
            vt.CONF_AUTO_REGULATION_PERIOD_MIN: 0,
        }
        | changes,
    )


async def house(
    hass: HomeAssistant,
    thermostat: MockConfigEntry,
    zone: str,
    room: float,
    target: float,
    *,
    pump: bool = False,
) -> MockConfigEntry:
    """VT's zone and the plugin's entry, set up through Home Assistant's start, the room at
    ``room`` °C and the zone heating towards ``target``: the plugin's entry. With ``pump``, the
    pump's and the hot water's signals too (a boiler with no hot water), the pump on."""
    assert await async_setup_component(
        hass,
        "input_number",
        {
            "input_number": {
                "living_radiator": NUMBER,
                "office_opening": NUMBER,
                "office_closing": NUMBER,
            }
        },
    )
    helpers = {"input_boolean": {"living_valve": {}, "office_heater": {}}}
    assert await async_setup_component(hass, "input_boolean", helpers)
    trv = {
        "platform": "generic_thermostat",
        "name": "office_trv",
        "heater": "input_boolean.office_heater",
        "target_sensor": "sensor.office_temperature",
    }
    assert await async_setup_component(hass, "climate", {"climate": trv})
    for sensor in ("living", "office"):
        hass.states.async_set(f"sensor.{sensor}_temperature", str(room), CELSIUS)
    hass.states.async_set("sensor.outdoor_temperature", "5.0", CELSIUS)
    signals = (Signal.FLAME, Signal.FLOW, *((Signal.PUMP_RUNNING,) if pump else ()))
    boiler = FakeBoiler(hass, signals)
    boiler.set_many({Signal.FLAME: False, Signal.FLOW: 30.0})
    if pump:
        hass.states.async_set(PUMP, "on")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Boiler",
        data={},
        options={
            "signals": boiler.mapping(),
            "boiler": {"class": "read_only", "dhw": "none"},
            "parameters": {"boiler_min_power": 4.0, "boiler_max_power": 25.0},
        },
    )
    hass.set_state(CoreState.starting)
    await setup(hass, thermostat)
    await setup(hass, entry)
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    await heat_to(hass, target, zone)
    return entry


def state_of(hass: HomeAssistant, entity_id: str) -> float:
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return float(state.state)


def zone_and_valve(kind: str) -> tuple[str, str]:
    return (OFFICE, OPENING) if kind == "over_climate_valve" else (LIVING, VALVE)


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize(
    ("changes", "room", "target", "share", "opening"),
    [case[1:] for case in CASES],
    ids=[case[0] for case in CASES],
)
async def test_the_way_for_the_water_is_the_opening_vt_sends_and_the_share_stays_vts(
    hass: HomeAssistant,
    freezer: Any,
    kind: str,
    changes: dict[str, Any],
    room: float,
    target: float,
    share: float,
    opening: int,
) -> None:
    """A plain valve, a minimum opening of 15 % (share 2 %, the valve at 17 %), an opening
    threshold of 10 % (share 8 %, the valve at 0), no demand: ``water_path`` is the valve
    entity's own opening over its ``max``; ``valve_open`` is still VT's share. The plugin does
    not take the share for the opening — the false and the missed warning of 0.3.0."""
    zone, valve = zone_and_valve(kind)
    thermostat = valve_zone(kind, **settings_of(changes))
    entry = await house(hass, thermostat, zone, room, target)
    await later(hass, freezer, 30.0)
    seen = entry.runtime_data.link.zone(zone)
    # What VT does, first: the entity is what VT sent.
    sent = state_of(hass, valve)
    if PINNED:
        assert sent == opening
        assert seen.valve_open == pytest.approx(share, abs=0.0051)
    # What the plugin reads: the opening on the valve, and VT's share beside it.
    assert seen.water_path_told is True
    assert seen.water_path == pytest.approx(sent / 100.0)


@pytest.mark.parametrize("kind", KINDS)
async def test_a_maximum_closing_keeps_a_floor_under_the_valve_the_share_does_not_show(
    hass: HomeAssistant, freezer: Any, kind: str
) -> None:
    """A maximum closing of 90 %: the valve is first opened (a higher target), then the demand
    goes to 0 — VT's share is 0 and the valve stands at 10 %, not at 0: the plugin reads 0.1,
    not the share's 0."""
    zone, valve = zone_and_valve(kind)
    thermostat = valve_zone(kind, **settings_of({MAX_CLOSING: 90}))
    entry = await house(hass, thermostat, zone, 19.0, 19.5)
    await later(hass, freezer, 30.0)
    link = entry.runtime_data.link
    assert state_of(hass, valve) > 10.0  # opened first
    opened = state_of(hass, valve)
    first = link.zone(zone)
    assert first.valve_open == pytest.approx(opened / 100.0, abs=0.0051)
    await heat_to(hass, 15.0, zone)  # the room above its target: no demand
    await later(hass, freezer, 30.0)
    seen = link.zone(zone)
    assert seen.valve_open == 0.0  # VT's share: none
    if PINNED:
        assert state_of(hass, valve) == 10.0  # what VT holds for its command
    # What the plugin reads: the valve, open and then at its floor, never the share's 0.
    assert first.water_path == pytest.approx(opened / 100.0)
    assert seen.water_path == pytest.approx(state_of(hass, valve) / 100.0)
    assert seen.water_path_told is True


async def test_an_over_valve_never_written_to_stays_at_its_own_opening(
    hass: HomeAssistant, freezer: Any
) -> None:
    """VT sends nothing while its own command does not change: an ``over_valve`` with a maximum
    closing of 90 % and no demand since the start was never written — it stands at 0, not at the
    floor of 10 % VT holds for its command. The plugin reads the valve, 0."""
    thermostat = valve_zone("over_valve", **settings_of({MAX_CLOSING: 90}))
    entry = await house(hass, thermostat, LIVING, 21.0, 19.0)
    await later(hass, freezer, 30.0)
    seen = entry.runtime_data.link.zone(LIVING)
    assert state_of(hass, VALVE) == 0.0
    assert (seen.water_path, seen.water_path_told) == (0.0, True)
    assert seen.valve_open == 0.0


async def test_a_real_over_switch_on_an_input_boolean_is_open_on_closed_off_not_known_lost(
    hass: HomeAssistant, freezer: Any
) -> None:
    """The relay: VT turns its ``input_boolean`` on for the on-part of its cycle and off after it
    (the room 2 K below its target: a duty of 0.76 of a 5-minute cycle). On, VT says a device is
    active — the way is open, 1; off with the room above its target, VT says none is active and
    the relay reads its own "off" — closed, 0; the relay lost, not known."""
    relay = "input_boolean.living_valve"
    entry = await house(hass, vt_thermostat(current=True), LIVING, 19.0, 21.0)
    await later(hass, freezer, 30.0)
    link = entry.runtime_data.link
    assert hass.states.get(relay).state == "on"  # type: ignore[union-attr]
    on = link.zone(LIVING)
    assert on.device_active is True
    await heat_to(hass, 15.0)  # the room above its target: VT switches the relay off
    await later(hass, freezer, 30.0)
    assert hass.states.get(relay).state == "off"  # type: ignore[union-attr]
    off = link.zone(LIVING)
    assert off.device_active is False
    await heat_to(hass, 21.0)  # demand again: VT turns it on by demand
    await later(hass, freezer, 30.0)
    assert hass.states.get(relay).state == "on"  # type: ignore[union-attr]
    assert link.zone(LIVING).device_active is True
    hass.states.async_set(relay, "unavailable")
    await hass.async_block_till_done()
    lost = link.zone(LIVING)
    assert lost.device_active is False  # VT says no device is active of a relay it cannot read
    assert hass.states.async_remove(relay)
    await hass.async_block_till_done()
    removed = link.zone(LIVING)
    # What the plugin reads of it: VT's word alone is not enough for "closed".
    assert (on.water_path, on.water_path_told) == (1.0, True)
    assert (off.water_path, off.water_path_told) == (0.0, True)
    assert (lost.water_path, lost.water_path_told) == (None, True)
    assert (removed.water_path, removed.water_path_told) == (None, True)


async def test_a_real_inverted_over_switch_is_read_by_what_vt_calls_active(
    hass: HomeAssistant, freezer: Any
) -> None:
    """``inverse_switch_command``: VT writes "off" to turn the relay on. With demand the relay
    reads "off" and VT says a device is active — open, 1; with no demand the relay reads "on"
    and VT says none is — closed, 0, the relay's "on" being its own "off". The relay lost: not
    known."""
    from custom_components.versatile_thermostat import const as vt

    relay = "input_boolean.living_valve"
    thermostat = vt_thermostat(current=True, **{vt.CONF_INVERSE_SWITCH: True})
    entry = await house(hass, thermostat, LIVING, 19.0, 21.0)
    await later(hass, freezer, 30.0)
    link = entry.runtime_data.link
    assert hass.states.get(relay).state == "off"  # type: ignore[union-attr]
    demand = link.zone(LIVING)
    assert demand.device_active is True
    await heat_to(hass, 15.0)
    await later(hass, freezer, 30.0)
    assert hass.states.get(relay).state == "on"  # type: ignore[union-attr]
    none = link.zone(LIVING)
    assert none.device_active is False
    hass.states.async_set(relay, "unavailable")
    await hass.async_block_till_done()
    lost = link.zone(LIVING)
    assert (demand.water_path, demand.water_path_told) == (1.0, True)
    assert (none.water_path, none.water_path_told) == (0.0, True)
    assert (lost.water_path, lost.water_path_told) == (None, True)


@pytest.mark.parametrize("kind", KINDS)
async def test_a_thermostat_turned_off_reads_its_valve_as_it_stands(
    hass: HomeAssistant, freezer: Any, kind: str
) -> None:
    """A thermostat turned off (``hvac_mode`` off) with its valve open before: the way is the
    valve entity's own opening then — whatever VT has sent it, and not VT's share, 0."""
    zone, valve = zone_and_valve(kind)
    entry = await house(hass, valve_zone(kind), zone, 19.0, 19.5)
    await later(hass, freezer, 30.0)
    assert state_of(hass, valve) > 5.0
    await hass.services.async_call(
        "climate", "set_hvac_mode", {"entity_id": zone, "hvac_mode": "off"}, blocking=True
    )
    await later(hass, freezer, 30.0)
    seen = entry.runtime_data.link.zone(zone)
    assert seen.heating_enabled is False
    assert seen.valve_open in (None, 0.0)
    assert seen.water_path_told is True
    assert seen.water_path == pytest.approx(state_of(hass, valve) / 100.0)


async def raise_time(hass: HomeAssistant, freezer: Any, entry: MockConfigEntry, minutes: int):
    """The clock on a minute at a time, the pump reported each time and the plugin's alarms
    read each time; the low-flow alarm at the end."""
    for _ in range(minutes):
        hass.states.async_set(PUMP, "on")
        await later(hass, freezer, 60.0)
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    return entry.runtime_data.data.alarms[AlarmKind.LOW_FLOW]


@pytest.mark.parametrize("kind", KINDS)
async def test_the_false_warning_of_a_minimum_opening_is_gone(
    hass: HomeAssistant, freezer: Any, kind: str
) -> None:
    """A minimum opening of 15 %: VT's share is 2 % while the valve stands at 17 %. Read by the
    share the warning came after its wait with the pump on and water going through the valve;
    read by the valve it never does."""
    zone, valve = zone_and_valve(kind)
    thermostat = valve_zone(kind, **settings_of({MIN_OPENING: "15"}))
    entry = await house(hass, thermostat, zone, 19.0, 18.6, pump=True)
    alarm = await raise_time(hass, freezer, entry, 3)
    assert state_of(hass, valve) > 5.0  # the valve VT sends
    assert entry.runtime_data.link.zone(zone).valve_open <= 0.05  # the share VT tells
    assert alarm.active is False
    alarm = await raise_time(hass, freezer, entry, 15)
    assert alarm.active is False
    assert alarm.value == pytest.approx(state_of(hass, valve) / 100.0)
    assert alarm.value > ZONE_OPEN


@pytest.mark.parametrize("kind", KINDS)
async def test_the_missed_warning_of_an_opening_threshold_comes(
    hass: HomeAssistant, freezer: Any, kind: str
) -> None:
    """An opening threshold of 10 %: VT's share is 8 % and the valve stands at 0. Read by the
    share the valve counted as open and the warning never came; read by the valve it comes, and
    not before its time: 5 minutes with the pump on and the flame known out (W61, R14)."""
    zone, valve = zone_and_valve(kind)
    thermostat = valve_zone(kind, **settings_of({THRESHOLD: 10}))
    entry = await house(hass, thermostat, zone, 19.0, 18.8, pump=True)
    alarm = await raise_time(hass, freezer, entry, 3)
    if PINNED:
        assert state_of(hass, valve) == 0.0
    assert entry.runtime_data.link.zone(zone).valve_open > 0.05
    assert alarm.active is False  # waiting
    alarm = await raise_time(hass, freezer, entry, 1)
    assert alarm.active is False  # 4 minutes: the pump's overrun after a burn
    alarm = await raise_time(hass, freezer, entry, 4)
    assert alarm.active is True  # 8 minutes at most: the flame out for over 5
    state = entry.runtime_data.link.zone(zone)
    assert state.water_path == pytest.approx(state_of(hass, valve) / 100.0)
    await heat_to(hass, 19.5, zone)  # demand again: the valve opens, the warning goes off
    alarm = await raise_time(hass, freezer, entry, 2)
    assert state_of(hass, valve) > 5.0
    assert alarm.active is False
    assert alarm.value > ZONE_OPEN


@pytest.mark.parametrize("kind", KINDS)
async def test_a_maximum_closing_floor_is_no_closed_valve_for_the_warning(
    hass: HomeAssistant, freezer: Any, kind: str
) -> None:
    """A maximum closing of 90 %: the valve opened first, the demand gone — VT's share is 0 and
    the valve stands at its floor of 10 %. With the pump on for 17 minutes the warning of 0.3.0
    came (the share said closed); read by the valve it does not, and its value is 0.1."""
    zone, valve = zone_and_valve(kind)
    thermostat = valve_zone(kind, **settings_of({MAX_CLOSING: 90}))
    entry = await house(hass, thermostat, zone, 19.0, 19.5, pump=True)
    await later(hass, freezer, 30.0)
    assert state_of(hass, valve) > 10.0  # opened first
    await heat_to(hass, 15.0, zone)  # the demand gone
    await later(hass, freezer, 30.0)
    assert entry.runtime_data.link.zone(zone).valve_open == 0.0  # VT's share
    if PINNED:
        assert state_of(hass, valve) == 10.0
    alarm = await raise_time(hass, freezer, entry, 17)
    assert alarm.active is False
    assert alarm.value == pytest.approx(state_of(hass, valve) / 100.0)
    assert alarm.value > ZONE_OPEN
    if PINNED:
        assert alarm.value == pytest.approx(0.1)


@pytest.mark.parametrize("kind", KINDS)
async def test_a_valve_open_by_demand_raises_no_warning(
    hass: HomeAssistant, freezer: Any, kind: str
) -> None:
    zone, _ = zone_and_valve(kind)
    entry = await house(hass, valve_zone(kind), zone, 19.0, 19.5, pump=True)
    alarm = await raise_time(hass, freezer, entry, 17)
    assert alarm.active is False
    assert alarm.value > ZONE_OPEN
