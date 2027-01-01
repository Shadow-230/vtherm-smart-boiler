"""Boiler signals from the entities the user mapped. Read-only: nothing here writes."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN

from ..const import MQTT_DOMAIN, OPENTHERM_GW_DOMAIN
from ..core.hand_back import RestartKind
from ..core.limits import Grid
from ..core.readings import BoilerSnapshot, Reading
from ..core.signals import GatewayOutdoor, Signal
from ..units import (
    celsius_to,
    parse_binary,
    parse_number,
    signal_value,
    temperature_to_celsius,
    temperature_unit_known,
    unitless_temperature,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant, State


def reported_at(state: State) -> float:
    """When the source last reported, changed or not (``last_reported`` since HA 2024.3)."""
    moment = getattr(state, "last_reported", None) or state.last_updated
    return moment.timestamp()


def changed_at(state: State) -> float:
    """When the state or anything reported with it last changed (``last_updated``): a report
    after it with nothing new is a repeat (I6)."""
    return state.last_updated.timestamp()


def unitless(hass: HomeAssistant) -> str | None:
    """The unit taken for a temperature entity that states none, by Home Assistant's own unit
    (I14.2, ``unitless_temperature``)."""
    return unitless_temperature(hass.config.units.temperature_unit)


def reading_from_state(
    signal: Signal,
    state: State | None,
    *,
    from_gateway: bool = False,
    unitless: str | None = "°C",
    unit: object = None,
) -> Reading:
    """A signal's reading from its entity's state; a missing entity is unknown.
    ``from_gateway``: the entity is the OpenTherm Gateway's — its 0 is unknown for pressure and
    measured temperatures (P-17, PB-21). ``unitless``: the unit of a temperature without one.
    ``unit``: the unit of a recorded state read without its attributes (I14.19) — the entity's
    unit now; a state's own unit comes first."""
    if state is None:
        return Reading(None, None)
    unit = state.attributes.get("unit_of_measurement", unit)
    value = signal_value(signal, state.state, unit, zero_is_unknown=from_gateway, unitless=unitless)
    return Reading(value, reported_at(state), changed_at(state))


# What stands for the OTGW firmware on MQTT, after the setpoint read-back: signals only a boiler
# interface carries, the first one mapped and registered by MQTT.
MQTT_GATEWAY_SIGNALS = (Signal.CH_SETPOINT, Signal.FLAME, Signal.FLOW)


def gateway_signals(
    hass: HomeAssistant,
    mapping: Mapping[Signal, str],
    over_mqtt: bool = False,
    read_back: str | None = None,
) -> frozenset[Signal]:
    """The mapped signals whose entity the OpenTherm Gateway reports (P-17, Q3.9): registered by
    ``opentherm_gw`` — on every connection, whatever its device file says (T8) —, or, on a
    gateway connected through its firmware's MQTT (``over_mqtt``: its readings tell the gateway's
    entities by their device, also while only monitoring), by ``mqtt`` on the same Home Assistant
    device as the setpoint read-back, else the first of ``MQTT_GATEWAY_SIGNALS``. No device on
    both counts as the same: entities written by hand in YAML have none, and an entity on a
    device of its own, as Zigbee2MQTT's, is never the gateway's. A sensor of something else
    written by hand reads as the gateway's: the cautious side, as its 0 is unknown and its fault
    flag needs the fault indication (provisional, K4). An entity not in the registry counts as
    none, and so does every MQTT entity on another connection: its 0 bar is a reading. The
    gateway's fault flags count only with the boiler's fault indication on — except
    ``opentherm_gw``'s boiler "Fault indication" itself (OpenTherm ID 0, in every status
    report), which is that indication and needs no gate. Read at setup, in the event loop."""
    from homeassistant.helpers import entity_registry as er

    registry = er.async_get(hass)
    reference = None
    if over_mqtt:
        candidates = (read_back, *(mapping.get(signal) for signal in MQTT_GATEWAY_SIGNALS))
        found = (registry.async_get(entity) for entity in candidates if entity)
        reference = next((e for e in found if e is not None and e.platform == MQTT_DOMAIN), None)
    result: set[Signal] = set()
    for signal, entity_id in mapping.items():
        entry = registry.async_get(entity_id)
        if entry is None:
            continue
        if entry.platform == OPENTHERM_GW_DOMAIN:
            if not entry.unique_id.endswith(OTGW_FAULT_INDICATION):
                result.add(signal)
        elif (
            reference is not None
            and entry.platform == MQTT_DOMAIN
            and entry.device_id == reference.device_id
        ):
            result.add(signal)
    return frozenset(result)


# How an integration reaches its device, in its manifest's ``iot_class``: through a cloud service.
CLOUD_IOT_CLASSES = frozenset({"cloud_polling", "cloud_push"})


def through_cloud(hass: HomeAssistant, entity_id: str) -> bool:
    """Whether the entity's integration works through a cloud service, as its manifest says. An
    entity not in the registry, of an integration not loaded or that does not say, counts as
    local: nothing is known of it. Wi-Fi alone says nothing, and a helper or an MQTT bridge in
    front of a cloud does not show here."""
    from homeassistant.helpers import entity_registry as er
    from homeassistant.loader import IntegrationNotLoaded, async_get_loaded_integration

    entry = er.async_get(hass).async_get(entity_id)
    if entry is None:
        return False
    try:
        integration = async_get_loaded_integration(hass, entry.platform)
    except IntegrationNotLoaded:
        return False
    return integration.iot_class in CLOUD_IOT_CLASSES


# ``opentherm_gw``'s boiler "Fault indication": its unique ID ends so — the boiler device
# (``OpenThermDeviceIdentifier.BOILER``) and pyotgw's ``DATA_SLAVE_FAULT_IND`` (pyotgw 2.2.3,
# Home Assistant 2026.9.3).
OTGW_FAULT_INDICATION = "-boiler-slave_fault_indication"


class EntityTransport:
    """Reads the mapped boiler entities from Home Assistant's state machine. ``gateway``: the
    signals the OpenTherm Gateway reports (``gateway_signals``, read at setup): their 0 bar is
    unknown, and their fault flags count only with the boiler's fault indication on. ``gated``:
    where the connection's readings tell those flags apart (T8: its file's fault gate), the
    signals whose fault flags wait for the indication; ``gateway``'s by default."""

    def __init__(
        self,
        hass: HomeAssistant,
        mapping: Mapping[Signal, str],
        gateway: frozenset[Signal] = frozenset(),
        gated: frozenset[Signal] | None = None,
    ) -> None:
        self._hass = hass
        self._mapping = dict(mapping)
        self._by_entity = {entity: signal for signal, entity in self._mapping.items()}
        self.gateway = frozenset(gateway)
        self.gated = self.gateway if gated is None else frozenset(gated)
        # The live outdoor readings' memory for the gateway's zero rule (PB-21, M1).
        self.outdoor = GatewayOutdoor()
        # When the boiler interface last sent each signal on its own MQTT topic, changed or not
        # (I6, decision 9; ``mqtt_reports``): a later report than Home Assistant's own.
        self.heard: Mapping[Signal, float] = {}

    @property
    def gateway_outdoor(self) -> bool:
        """Whether the outdoor temperature comes from the OpenTherm Gateway, whose 0 is not always
        a reading (``core.signals.GatewayOutdoor``)."""
        return Signal.OUTDOOR in self.gateway

    def signal_of(self, entity_id: str) -> Signal | None:
        return self._by_entity.get(entity_id)

    def reading(self, signal: Signal) -> Reading:
        """The live reading; its report time the later of Home Assistant's and the last message
        the interface sent for it, where one was heard."""
        found = self.reading_of(signal, self._hass.states.get(self._mapping[signal]))
        heard = self.heard.get(signal)
        if heard is None or found.reported_at is None or heard <= found.reported_at:
            return found
        return Reading(found.value, heard, found.changed_at)

    def reading_of(
        self,
        signal: Signal,
        state: State | None,
        outdoor: GatewayOutdoor | None = None,
        unit: object = None,
    ) -> Reading:
        """A state of the signal's entity as a reading — the live one, or a recorded one. The
        gateway's outdoor temperature goes through its zero rule (PB-21, M1), with ``outdoor``
        as the memory — recorded states in time order bring their own; the live one by
        default. ``unit``: a recorded state's unit where it was read without its attributes
        (I14.19)."""
        no_unit = unitless(self._hass)
        if signal is Signal.OUTDOOR and self.gateway_outdoor:
            memory = self.outdoor if outdoor is None else outdoor
            reading = reading_from_state(signal, state, unitless=no_unit, unit=unit)
            return Reading(memory.read(reading.value), reading.reported_at, reading.changed_at)
        return reading_from_state(
            signal, state, from_gateway=signal in self.gateway, unitless=no_unit, unit=unit
        )

    def snapshot(self, now: float) -> BoilerSnapshot:
        """Every mapped signal at ``now``; an unmapped signal is absent."""
        return BoilerSnapshot(now, {signal: self.reading(signal) for signal in self._mapping})


FLOW_LOW, FLOW_HIGH = -20.0, 110.0


def read_temperature(hass: HomeAssistant, entity_id: str) -> Reading:
    """A water temperature entity (e.g. a mixed circuit's flow) in °C, plausibility-checked."""
    return temperature_from_state(hass.states.get(entity_id), unitless(hass))


def temperature_from_state(state: State | None, unitless: str | None = "°C") -> Reading:
    if state is None:
        return Reading(None, None)
    number = parse_number(state.state)
    value = (
        None
        if number is None
        else temperature_to_celsius(number, state.attributes.get("unit_of_measurement"), unitless)
    )
    if value is not None and not FLOW_LOW <= value <= FLOW_HIGH:
        value = None
    return Reading(value, reported_at(state), changed_at(state))


def relay_hvac_modes(state: State | None) -> set[str] | None:
    """The modes a boiler thermostat entity offers (``hvac_modes``); ``None`` where not known —
    the entity not there, or not reporting them."""
    if state is None:
        return None
    modes = state.attributes.get("hvac_modes")
    if not isinstance(modes, list | tuple) or not modes:
        return None
    return {str(mode) for mode in modes}


def read_on_off(hass: HomeAssistant, entity_id: str) -> bool | None:
    """An on/off entity (e.g. an echo of heating on/off); anything else is unknown."""
    state = hass.states.get(entity_id)
    return None if state is None else parse_binary(state.state)


def read_way_open(hass: HomeAssistant, entity_id: str) -> bool | None:
    """W61 (R8): whether the way for the water a circuit run by other automation has is open — a
    sensor, a switch, a helper or a valve: "on" or "open" is yes; any other state, "opening" too,
    is no (the water may not flow yet); unavailable, unknown or no such entity cannot be read."""
    state = hass.states.get(entity_id)
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None
    return state.state in ("on", "open")


def read_weather_temperature(hass: HomeAssistant, entity_id: str) -> Reading:
    """The current temperature of a weather entity, in °C."""
    return weather_from_state(hass.states.get(entity_id))


def weather_from_state(state: State | None) -> Reading:
    if state is None:
        return Reading(None, None)
    number = parse_number(state.attributes.get("temperature"))
    value = (
        None
        if number is None
        else temperature_to_celsius(number, state.attributes.get("temperature_unit"))
    )
    if value is not None and not -60.0 <= value <= 60.0:
        value = None
    return Reading(value, reported_at(state), changed_at(state))


def read_bounds(hass: HomeAssistant, entity_id: str) -> tuple[float | None, float | None]:
    """The ``min`` and ``max`` a number or input_number entity accepts, in °C; ``None`` where
    unknown — also in a unit that is not a temperature."""
    return bounds_from_state(hass.states.get(entity_id), unitless(hass))


def bounds_from_state(
    state: State | None, unitless: str | None = "°C"
) -> tuple[float | None, float | None]:
    if state is None:
        return None, None
    unit = state.attributes.get("unit_of_measurement")
    unit = unit if isinstance(unit, str) else None

    def celsius(key: str) -> float | None:
        number = parse_number(state.attributes.get(key))
        return None if number is None else temperature_to_celsius(number, unit, unitless)

    return celsius("min"), celsius("max")


def temperature_unit_of(hass: HomeAssistant, entity_id: str) -> bool | None:
    """Whether an entity's unit is a temperature unit (none counts as °C where Home Assistant
    runs in °C, as unknown where it runs in °F — I14.2); ``None`` when the entity is missing."""
    state = hass.states.get(entity_id)
    if state is None:
        return None
    unit = state.attributes.get("unit_of_measurement")
    return temperature_unit_known(unit if isinstance(unit, str) else None, unitless(hass))


def read_grid(hass: HomeAssistant, entity_id: str) -> Grid | None:
    """A setpoint entity's grid in its own unit (P-15)."""
    state = hass.states.get(entity_id)
    return grid_from_state(state, step_scale(hass, state), unitless(hass))


def step_scale(hass: HomeAssistant, state: State | None) -> float:
    """PB-42: Home Assistant shows a temperature ``number`` in the system's unit (or one the
    user picked) but keeps its ``step`` in the device's own unit (HA 2026.9.3,
    ``number/__init__.py``, ``_calculate_step``): the factor that turns that step into the
    shown unit — 1.8 for a °C device shown in °F. 1 where the units match, for any other
    domain, or where the device's unit is not known (the entity object not found: assumed
    the shown unit, as before)."""
    if state is None or state.domain != "number":
        return 1.0
    component = hass.data.get("number")
    get_entity = getattr(component, "get_entity", None)
    entity = get_entity(state.entity_id) if callable(get_entity) else None
    native = getattr(entity, "native_unit_of_measurement", None)
    shown = state.attributes.get("unit_of_measurement")
    native_k, shown_k = _kelvin_size(native), _kelvin_size(shown)
    if native is None or native_k is None or shown_k is None:
        return 1.0
    return shown_k / native_k


def _kelvin_size(unit: object) -> float | None:
    """How many of a temperature unit make one kelvin; ``None`` for a unit that is not one."""
    zero, one = celsius_to(0.0, unit), celsius_to(1.0, unit)
    return None if zero is None or one is None else one - zero


def grid_from_state(
    state: State | None, step_scale: float = 1.0, unitless: str | None = "°C"
) -> Grid | None:
    """A number or input_number entity's grid: its ``step``, counted from its ``min`` (else 0),
    within its ``min`` and ``max``, in its own unit, with that unit's conversion from °C.
    ``step_scale`` turns the ``step`` into the shown unit (PB-42, ``step_scale()``);
    ``unitless`` is the unit of an entity without one (I14.2). ``None`` without a step above 0,
    or in a unit that is not a temperature."""
    if state is None:
        return None
    unit = state.attributes.get("unit_of_measurement")
    zero, one = celsius_to(0.0, unit, unitless), celsius_to(1.0, unit, unitless)
    step = shown_step(state, step_scale)
    if zero is None or one is None or step is None:
        return None
    return Grid(
        step,
        parse_number(state.attributes.get("min")),
        parse_number(state.attributes.get("max")),
        scale=one - zero,
        offset=zero,
    )


def shown_step(state: State, step_scale: float = 1.0) -> float | None:
    """A number entity's ``step`` in its shown unit (PB-42); ``None`` without a step above 0."""
    step = parse_number(state.attributes.get("step"))
    return None if step is None or step <= 0 else step * step_scale


_DURATION_UNITS = frozenset({"ms", "s", "min", "h", "d", "w"})


def restart_reading(state: State | None) -> tuple[float | None, RestartKind]:
    """A restart indicator's value and what kind it is: a timestamp sensor is a boot time; a
    duration is an uptime; any other number a restart counter. ``None``: not known."""
    if state is None:
        return None, RestartKind.COUNTER
    attributes = state.attributes
    if attributes.get("device_class") == "timestamp":
        from homeassistant.util import dt as dt_util

        try:
            moment = dt_util.parse_datetime(state.state)
            boot = None if moment is None else moment.timestamp()
        except ValueError, OverflowError:
            boot = None  # a date that does not exist, or beyond the clock's range (PB-41)
        return boot, RestartKind.BOOT_TIME
    unit = attributes.get("unit_of_measurement")
    duration = attributes.get("device_class") == "duration" or (
        isinstance(unit, str) and unit in _DURATION_UNITS
    )
    kind = RestartKind.UPTIME if duration else RestartKind.COUNTER
    return parse_number(state.state), kind
