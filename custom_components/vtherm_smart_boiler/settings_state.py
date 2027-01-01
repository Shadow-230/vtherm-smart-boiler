"""What the plugin sees now, as one line that opens a settings screen (I15.4, the owner's decision
8 of 2026-11-30: "entering a screen, the user sees the current state first, then the settings to
change").

The line is built from what the running plugin holds already — the boiler's last readings and
their health, the monitor's alarms and last analysis, the rooms VT hands over, control's state —
in Home Assistant's language (the ``state_now`` texts) and unit. Nothing is read for it alone;
where the plugin does not run (the first setup) or has no data yet, there is no line.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .core.demand import zone_calls
from .core.installation import HeatSource
from .core.signal_check import SignalStatus
from .core.signals import Signal
from .units import format_temperature, number_text

if TYPE_CHECKING:
    from .coordinator import MonitorData, SmartBoilerCoordinator

# The texts: each screen's line, and the words a line is filled with.
STATE_NOW = "state_now"
STATE_WORD = "state_word"
NOTHING = "—"  # a value not known, or not mapped

# Which line each settings form opens with; a form not listed has none (the confirmations, the
# Boiler page's own form).
_CONTROL_STEPS = (
    "mode", "room_limits", "control", "control_entity", "control_relay", "control_curve",
    "control_behaviour", "control_alarms",
)  # fmt: skip
LINE_OF_STEP: Mapping[str, str] = {
    "level": "general",
    "connection": "connection",
    "interface": "connection",
    "heating": "heating",
    "hot_water": "hot_water",
    "faults": "faults",
    "gas_power": "gas_power",
    "wired_thermostat": "wired_thermostat",
    "circuit": "circuit",
    **dict.fromkeys(_CONTROL_STEPS, "control"),
}


class _Line:
    """One screen's line: its text's key, the values put in it, and the words — each a
    ``state_word`` text's key, put in in Home Assistant's language."""

    def __init__(self, key: str, words: Mapping[str, str] | None = None, **values: str) -> None:
        self.key = key
        self.values = values
        self.words = dict(words or {})


def _degrees(value: float | None, system: str) -> str:
    return NOTHING if value is None else format_temperature(value, system)


def _flag(value: bool | None, on: str, off: str) -> str:
    """A word's key for a flag; ``unknown`` where it is not known."""
    if value is None:
        return "unknown"
    return on if value else off


def _general(coordinator: SmartBoilerCoordinator, data: MonitorData) -> _Line:
    since = dt_util.as_local(dt_util.utc_from_timestamp(data.monitoring_since))
    return _Line("general", since=since.date().isoformat())


def _connection(coordinator: SmartBoilerCoordinator, data: MonitorData) -> _Line:
    """Whether the boiler's signals are current: how many of those mapped are not."""
    mapped = [h for h in data.health.values() if h.status is not SignalStatus.NOT_MAPPED]
    if not mapped:
        return _Line("connection_none")
    late = [h for h in mapped if h.status is not SignalStatus.OK]
    if not late:
        return _Line("connection_current", total=str(len(mapped)))
    return _Line("connection_stale", count=str(len(late)), total=str(len(mapped)))


def _heating(coordinator: SmartBoilerCoordinator, data: MonitorData) -> _Line:
    snapshot, system = data.snapshot, coordinator.system
    modulation = snapshot.number(Signal.MODULATION)
    return _Line(
        "heating",
        flow=_degrees(snapshot.number(Signal.FLOW), system),
        **{"return": _degrees(snapshot.number(Signal.RETURN), system)},
        words={"flame": _flag(snapshot.flag(Signal.FLAME), "on", "off")},
        modulation=NOTHING if modulation is None else f"{number_text(modulation, 0)} %",
    )


def _hot_water(coordinator: SmartBoilerCoordinator, data: MonitorData) -> _Line:
    snapshot, system = data.snapshot, coordinator.system
    return _Line(
        "hot_water",
        temperature=_degrees(snapshot.number(Signal.DHW_TEMPERATURE), system),
        setpoint=_degrees(snapshot.number(Signal.DHW_SETPOINT), system),
        words={"charging": _flag(snapshot.flag(Signal.DHW_ACTIVE), "charging", "not_charging")},
    )


def _faults(coordinator: SmartBoilerCoordinator, data: MonitorData) -> _Line:
    """The pressure, the monitor's alarms on, and the burner's starts over the last 24 hours —
    the monitor's last analysis."""
    pressure = data.snapshot.number(Signal.PRESSURE)
    day = None if data.analysis is None else data.analysis.day
    starts = None if day is None else day.heating.starts + day.dhw.starts + day.unknown.starts
    return _Line(
        "faults",
        pressure=NOTHING if pressure is None else f"{number_text(pressure, 1)} bar",
        alarms=str(sum(1 for alarm in data.alarms.values() if alarm.active)),
        starts=NOTHING if starts is None else str(starts),
    )


def _gas_power(coordinator: SmartBoilerCoordinator, data: MonitorData) -> _Line:
    """The gas — or energy — over the last 24 hours, in the meter's unit; estimated, in the gas
    figures' (kg for LPG, else m³)."""
    day = None if data.analysis is None else data.analysis.day
    gas = None if day is None else day.gas
    if gas is None:
        return _Line("gas_power", gas=NOTHING)
    meter = coordinator.config.signals.get(Signal.GAS_METER)
    state = coordinator.hass.states.get(meter) if meter else None
    unit = None if state is None else state.attributes.get("unit_of_measurement")
    if not unit:
        unit = "kg" if coordinator.config.panel.heat_source is HeatSource.LPG else "m³"
    return _Line("gas_power", gas=f"{number_text(gas.amount, 2)} {unit}")


def _wired_thermostat(coordinator: SmartBoilerCoordinator, data: MonitorData) -> _Line:
    snapshot, system = data.snapshot, coordinator.system
    return _Line(
        "wired_thermostat",
        setpoint=_degrees(snapshot.number(Signal.ROOM_SETPOINT), system),
        room=_degrees(snapshot.number(Signal.ROOM_TEMPERATURE), system),
    )


def _circuit(
    coordinator: SmartBoilerCoordinator, data: MonitorData, index: int | None
) -> _Line | None:
    """The rooms of the circuit the form edits that call for heat, of its rooms, and its water —
    its own flow sensor, else the boiler's flow. None for a circuit not running yet."""
    circuits = coordinator.config.installation.circuits
    if index is None or index >= len(circuits):
        return None
    circuit_id = circuits[index].circuit_id
    zones = [zone for zone in data.zones.values() if circuit_id in zone.circuit_ids]
    # As the sensor "Calling for heat" counts them.
    calling = sum(
        1 for zone in zones if zone.state.is_known(data.now, None) and zone_calls(zone.state)
    )
    water = data.snapshot.number(Signal.FLOW)
    own = coordinator.config.circuit_flow_entities.get(circuit_id)
    if own:
        state = coordinator.hass.states.get(own)
        try:
            water = float(state.state) if state is not None else None
        except ValueError:
            water = None
    return _Line(
        "circuit",
        calling=str(calling),
        rooms=str(len(zones)),
        water=_degrees(water, coordinator.system),
    )


def _control(coordinator: SmartBoilerCoordinator) -> _Line:
    """Control on or off and, where it waits or could not run now, its first reason as the
    control state names it."""
    unit = getattr(coordinator, "control", None)
    if unit is None or unit.hand_back_only:
        return _Line("control_none")
    blockers = unit.status.blockers
    path = f"component.{DOMAIN}.entity.binary_sensor.control.state_attributes.blockers.state"
    why = coordinator.texts.get(f"{path}.{blockers[0]}", blockers[0]) if blockers else ""
    if unit.enabled:
        return _Line("control_waiting", why=why) if blockers else _Line("control_on")
    return _Line("control_off_blocked", why=why) if blockers else _Line("control_off")


_LINES: Mapping[str, Callable[[SmartBoilerCoordinator, MonitorData], _Line]] = {
    "general": _general,
    "connection": _connection,
    "heating": _heating,
    "hot_water": _hot_water,
    "faults": _faults,
    "gas_power": _gas_power,
    "wired_thermostat": _wired_thermostat,
}


def state_line(
    coordinator: SmartBoilerCoordinator, step_id: str, circuit_index: int | None = None
) -> _Line | None:
    """The line the form ``step_id`` opens with, before its words are put in; ``None`` where it
    has none, or the monitor has no data yet."""
    kind = LINE_OF_STEP.get(step_id)
    if kind == "control":
        return _control(coordinator)
    data = coordinator.data
    if kind is None or data is None:
        return None
    if kind == "circuit":
        return _circuit(coordinator, data, circuit_index)
    return _LINES[kind](coordinator, data)


async def async_state_line(
    hass: HomeAssistant,
    coordinator: SmartBoilerCoordinator,
    step_id: str,
    circuit_index: int | None = None,
) -> str:
    """The line, in Home Assistant's language, and a blank line after it so the form's own text
    starts a paragraph; empty where there is none."""
    line = state_line(coordinator, step_id, circuit_index)
    if line is None:
        return ""
    texts: dict[str, Any] = await async_get_translations(
        hass, hass.config.language, "selector", [DOMAIN]
    )
    prefix = f"component.{DOMAIN}.selector"
    text = str(texts.get(f"{prefix}.{STATE_NOW}.options.{line.key}", ""))
    if not text:
        return ""
    words = {
        name: str(texts.get(f"{prefix}.{STATE_WORD}.options.{word}", word))
        for name, word in line.words.items()
    }
    for name, value in (line.values | words).items():
        text = text.replace(f"{{{name}}}", value)
    return f"{text}\n\n"
