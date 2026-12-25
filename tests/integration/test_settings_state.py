"""I15.4 (the owner's decision 8 of 2026-11-30): every settings screen opens with one line of
what the plugin sees now, then what can be changed — through a description placeholder, in Home
Assistant's language and unit; none where the plugin does not run (the first setup)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from custom_components.vtherm_smart_boiler import settings_state
from custom_components.vtherm_smart_boiler.core.alarms import Alarm, AlarmKind
from custom_components.vtherm_smart_boiler.core.installation import HeatSource
from custom_components.vtherm_smart_boiler.core.readings import BoilerSnapshot, Reading, ZoneState
from custom_components.vtherm_smart_boiler.core.signal_check import SignalHealth, SignalStatus
from custom_components.vtherm_smart_boiler.core.signals import Signal

from .harness import FakeBoiler
from .test_setup import entry_for, setup

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

NOW = 1_800_000_000.0


def _snapshot(**values: Any) -> BoilerSnapshot:
    return BoilerSnapshot(NOW, {Signal(k): Reading(v, NOW) for k, v in values.items()})


def _data(**changes: Any) -> SimpleNamespace:
    """What the monitor holds, as ``MonitorData`` has it — only what the lines read."""
    data = {
        "snapshot": _snapshot(),
        "health": {},
        "alarms": {},
        "zones": {},
        "analysis": None,
        "monitoring_since": NOW,
    }
    return SimpleNamespace(**(data | changes))


def _coordinator(hass: HomeAssistant | None = None, **changes: Any) -> SimpleNamespace:
    config = SimpleNamespace(
        signals={},
        panel=SimpleNamespace(heat_source=HeatSource.GAS),
        installation=SimpleNamespace(circuits=[SimpleNamespace(circuit_id="main")]),
        circuit_flow_entities={},
    )
    found = {
        "data": _data(),
        "system": "°C",
        "control": None,
        "texts": {},
        "config": config,
        "hass": hass,
    }
    return SimpleNamespace(**(found | changes))


def _line(coordinator: Any, step: str, index: int | None = None) -> tuple[str, dict[str, str]]:
    line = settings_state.state_line(coordinator, step, index)
    assert line is not None
    return line.key, line.values | line.words


def test_a_form_that_only_confirms_has_no_line() -> None:
    assert settings_state.state_line(_coordinator(), "confirm_blocking") is None
    assert settings_state.state_line(_coordinator(data=None), "heating") is None


def test_the_boilers_panels_read_its_last_readings() -> None:
    snapshot = _snapshot(
        flow=45.0,
        dhw_temperature=52.5,
        dhw_active=False,
        pressure=1.45,
        room_setpoint=20.5,
        flame=True,
        modulation=37.6,
    )
    coordinator = _coordinator(data=_data(snapshot=snapshot))
    assert _line(coordinator, "heating") == (
        "heating",
        {"flow": "45 °C", "return": "—", "flame": "on", "modulation": "38 %"},
    )
    assert _line(coordinator, "hot_water") == (
        "hot_water",
        {"temperature": "52.5 °C", "setpoint": "—", "charging": "not_charging"},
    )
    assert _line(coordinator, "wired_thermostat") == (
        "wired_thermostat",
        {"setpoint": "20.5 °C", "room": "—"},
    )
    unknown = _coordinator()
    assert _line(unknown, "heating")[1]["flame"] == "unknown"
    assert _line(unknown, "heating")[1]["modulation"] == "—"
    assert _line(unknown, "hot_water")[1]["charging"] == "unknown"
    charging = _coordinator(data=_data(snapshot=_snapshot(dhw_active=True)))
    assert _line(charging, "hot_water")[1]["charging"] == "charging"


def test_faults_and_safety_reads_the_pressure_the_alarms_and_the_starts() -> None:
    alarms = {
        AlarmKind.PRESSURE_LOW: Alarm(AlarmKind.PRESSURE_LOW, True),
        AlarmKind.PRESSURE_HIGH: Alarm(AlarmKind.PRESSURE_HIGH, False),
        AlarmKind.FLUE_GAS_HIGH: Alarm(AlarmKind.FLUE_GAS_HIGH, None),
    }
    stats = SimpleNamespace(starts=2)
    day = SimpleNamespace(heating=stats, dhw=stats, unknown=SimpleNamespace(starts=1), gas=None)
    data = _data(
        snapshot=_snapshot(pressure=1.45), alarms=alarms, analysis=SimpleNamespace(day=day)
    )
    assert _line(_coordinator(data=data), "faults") == (
        "faults",
        {"pressure": "1.4 bar", "alarms": "1", "starts": "5"},
    )
    assert _line(_coordinator(), "faults")[1] == {"pressure": "—", "alarms": "0", "starts": "—"}


@pytest.mark.parametrize(
    ("meter_unit", "source", "expected"),
    [("m³", HeatSource.GAS, "1.23 m³"), (None, HeatSource.LPG, "1.23 kg"), (None, None, "1.23 m³")],
)
async def test_gas_and_power_reads_the_last_days_gas(
    hass: HomeAssistant, meter_unit: str | None, source: HeatSource | None, expected: str
) -> None:
    day = SimpleNamespace(gas=SimpleNamespace(amount=1.234))
    coordinator = _coordinator(hass, data=_data(analysis=SimpleNamespace(day=day)))
    coordinator.config.panel.heat_source = source
    if meter_unit is not None:
        hass.states.async_set("sensor.gas", "10", {"unit_of_measurement": meter_unit})
        coordinator.config.signals = {Signal.GAS_METER: "sensor.gas"}
    assert _line(coordinator, "gas_power") == ("gas_power", {"gas": expected})
    assert _line(_coordinator(hass), "gas_power") == ("gas_power", {"gas": "—"})


def test_the_connection_says_whether_the_signals_are_current() -> None:
    ok, late = SignalStatus.OK, SignalStatus.STALE
    health = {
        Signal.FLAME: SignalHealth(ok, True),
        Signal.FLOW: SignalHealth(late, True),
        Signal.RETURN: SignalHealth(SignalStatus.NOT_MAPPED, False),
    }
    assert _line(_coordinator(data=_data(health=health)), "interface") == (
        "connection_stale",
        {"count": "1", "total": "2"},
    )
    health[Signal.FLOW] = SignalHealth(ok, True)
    assert _line(_coordinator(data=_data(health=health)), "connection") == (
        "connection_current",
        {"total": "2"},
    )
    assert _line(_coordinator(), "connection") == ("connection_none", {})


def test_general_says_since_when_the_plugin_watches() -> None:
    key, values = _line(_coordinator(), "level")
    assert key == "general"
    assert len(values["since"]) == 10  # a date, YYYY-MM-DD


async def test_a_circuit_reads_its_rooms_and_its_water(hass: HomeAssistant) -> None:
    def zone(circuits: tuple[str, ...], calling: bool | None) -> SimpleNamespace:
        state = ZoneState("z", heating_enabled=True, calling=calling, reported_at=1000.0)
        return SimpleNamespace(circuit_ids=circuits, state=state)

    zones = {"a": zone(("main",), True), "b": zone(("main",), False), "c": zone(("x",), True)}
    data = _data(zones=zones, snapshot=_snapshot(flow=50.0))
    data.now = 1000.0
    coordinator = _coordinator(hass, data=data)
    assert _line(coordinator, "circuit", 0) == (
        "circuit",
        {"calling": "1", "rooms": "2", "water": "50 °C"},
    )
    assert settings_state.state_line(coordinator, "circuit", None) is None
    assert settings_state.state_line(coordinator, "circuit", 1) is None  # being added
    coordinator.config.circuit_flow_entities = {"main": "sensor.mixed"}
    hass.states.async_set("sensor.mixed", "35.5")
    assert _line(coordinator, "circuit", 0)[1]["water"] == "35.5 °C"  # its own sensor
    hass.states.async_set("sensor.mixed", "unavailable")
    assert _line(coordinator, "circuit", 0)[1]["water"] == "—"
    hass.states.async_remove("sensor.mixed")
    assert _line(coordinator, "circuit", 0)[1]["water"] == "—"


@pytest.mark.parametrize(
    ("unit", "expected"),
    [
        (None, ("control_none", {})),
        (SimpleNamespace(hand_back_only=True), ("control_none", {})),
        (SimpleNamespace(hand_back_only=False, enabled=True), ("control_on", {})),
    ],
)
def test_control_says_on_or_off(unit: Any, expected: tuple[str, dict[str, str]]) -> None:
    if unit is not None and not unit.hand_back_only:
        unit.status = SimpleNamespace(blockers=())
    assert _line(_coordinator(control=unit), "mode") == expected


@pytest.mark.parametrize(
    ("enabled", "blockers", "expected"),
    [
        (True, ("ha_starting",), ("control_waiting", {"why": "Home Assistant is starting"})),
        (False, ("ha_starting",), ("control_off_blocked", {"why": "Home Assistant is starting"})),
        (False, (), ("control_off", {})),
        (True, ("not_translated",), ("control_waiting", {"why": "not_translated"})),
    ],
)
def test_control_says_why_it_waits_or_could_not_run(
    enabled: bool, blockers: tuple[str, ...], expected: tuple[str, dict[str, str]]
) -> None:
    path = "component.vtherm_smart_boiler.entity.binary_sensor.control.state_attributes"
    texts = {f"{path}.blockers.state.ha_starting": "Home Assistant is starting"}
    unit = SimpleNamespace(
        hand_back_only=False, enabled=enabled, status=SimpleNamespace(blockers=blockers)
    )
    assert _line(_coordinator(control=unit, texts=texts), "control_curve") == expected


async def test_the_line_is_in_home_assistants_language_and_unit(hass: HomeAssistant) -> None:
    hass.config.language = "pl"
    hass.config.units = US_CUSTOMARY_SYSTEM
    snapshot = _snapshot(flow=45.0, flame=True)
    coordinator = _coordinator(hass, data=_data(snapshot=snapshot), system="°F")
    line = await settings_state.async_state_line(hass, coordinator, "heating")
    assert line == "Teraz: zasilanie 113 °F, powrót —, płomień wł., modulacja —.\n\n"
    assert await settings_state.async_state_line(hass, coordinator, "page") == ""


async def test_a_line_without_its_text_is_left_out(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def none(*_args: Any) -> dict[str, str]:
        return {}

    monkeypatch.setattr(settings_state, "async_get_translations", none)
    assert await settings_state.async_state_line(hass, _coordinator(hass), "level") == ""


async def test_every_options_screen_opens_with_the_line_and_the_setup_with_none(
    hass: HomeAssistant,
) -> None:
    """The running entry's forms say what it sees now first; the setup's — the plugin not
    running yet — say nothing of it."""
    from homeassistant.config_entries import SOURCE_USER

    from custom_components.vtherm_smart_boiler.const import DOMAIN

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["step_id"] == "connection"
    assert result["description_placeholders"]["now"] == ""
    hass.config_entries.flow.async_abort(result["flow_id"])
    boiler = FakeBoiler(hass, (Signal.FLAME, Signal.FLOW))
    boiler.set_many({Signal.FLAME: True, Signal.FLOW: 45.0})
    entry = entry_for(boiler)
    await setup(hass, entry)
    options = hass.config_entries.options
    for item, start in (
        ("heating", "Now: flow 45 °C, return —, flame on, modulation —."),
        ("level", "Now: watching the boiler since "),
        ("connection", "Now: every boiler signal is current (2)."),
        ("circuit_1", "Now: rooms calling for heat 0 of 0, water 45 °C."),
        ("mode", "Now: no control, monitoring only."),
    ):
        menu = await options.async_init(entry.entry_id)
        form = await options.async_configure(menu["flow_id"], {"next_step_id": item})
        assert form["type"] is FlowResultType.FORM, item
        assert form["description_placeholders"]["now"].startswith(start), item
        options.async_abort(form["flow_id"])
