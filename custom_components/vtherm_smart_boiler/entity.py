"""Base of the plugin's entities: one device per installation, translated names, and the
missing-data rule: an entity of a feature the configuration leaves inactive is not created, and
one whose feature turns inactive while it runs is unavailable (Y4)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import Any

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .control import ControlStatus, ControlUnit
from .coordinator import SmartBoilerCoordinator
from .core.controller import ControlMode
from .core.outdoor_cutoff import CutoffState
from .core.signal_check import Feature, FeatureStatus
from .units import FAHRENHEIT, system_unit, to_shown

# Y4: the entities of each feature, by key. The boiler diagnosis (key "verdict") keeps its sensor
# without a flame signal: it says itself that there is no diagnosis without one (S-43).
FEATURE_ENTITIES: Mapping[Feature, tuple[str, ...]] = MappingProxyType(
    {
        Feature.CYCLES: (
            "starts_per_hour",
            "median_burn",
            "burner_hours",
            "short_burn_share",
            "alarm_frequent_starts",
            # I14.15: since the boiler last stopped, and the rooms that keep calling meanwhile.
            "since_boiler_stopped",
            "rooms_keep_calling",
        ),
        Feature.CONDENSING: ("condensing_share",),
        Feature.GAS: ("gas_per_degree_day",),
        Feature.DEGREE_DAYS: ("degree_days", "change_report"),
        Feature.FLUE_GAS_WARNING: ("alarm_flue_gas_high", "alarm_flue_gas_rising"),
        Feature.PRESSURE_WARNING: ("alarm_pressure_high",),
        Feature.ADD_WATER: ("alarm_pressure_low",),
        Feature.PRESSURE_TREND: ("alarm_pressure_falling",),
        Feature.HYSTERESIS_DRIFT: ("alarm_hysteresis_drift",),
        Feature.UNSTABLE_IGNITION: ("alarm_unstable_ignition",),
        Feature.LOW_FLOW: ("alarm_low_flow",),
        Feature.OUTDOOR_CHECK: ("outdoor_sensor_problem", "alarm_outdoor_sensor_suspect"),
        Feature.COMFORT_CORRECTION: ("reset_comfort_correction", "alarm_correction_at_limit"),
        Feature.CIRCUIT_OVERSHOOT_ALARM: ("alarm_circuit_too_hot",),
        Feature.LOWEST_WATER_SUGGESTION: ("lowest_water_suggestion",),
        Feature.RELAY_PROOF: ("alarm_boiler_not_responding",),
        Feature.FORECASTS: ("forecast_snapshots",),
        Feature.LONG_RUN: ("long_burn",),
    }
)
_FEATURE_OF = {key: feature for feature, keys in FEATURE_ENTITIES.items() for key in keys}


def feature_of(key: str) -> Feature | None:
    """The feature an entity key belongs to; ``None`` for one of no feature."""
    return _FEATURE_OF.get(key)


def feature_configured(coordinator: SmartBoilerCoordinator, key: str) -> bool:
    """Whether the entity ``key`` is created: its feature is not inactive by the configuration
    alone — nothing known only at run time keeps an entity from being created."""
    feature = feature_of(key)
    if feature is None:
        return True
    return coordinator.configured_features()[feature].status is not FeatureStatus.INACTIVE


def feature_active(coordinator: SmartBoilerCoordinator, key: str) -> bool:
    """Whether the entity ``key`` is available as far as its feature goes: not inactive by the
    configuration and the zones' valves as they report."""
    feature = feature_of(key)
    data = coordinator.data
    if feature is None or data is None:
        return True
    state = data.features.get(feature)
    return state is None or state.status is not FeatureStatus.INACTIVE


def coded_text(
    coordinator: SmartBoilerCoordinator,
    platform: str,
    key: str,
    attribute: str,
    codes: Iterable[str],
) -> str:
    """P-39: codes of a list attribute as one text in Home Assistant's language — each from
    the entity's ``state_attributes.<attribute>.state.<code>``, English where the language has
    none, the code itself where no text exists — joined with ", " (provisional, K4)."""
    return ", ".join(code_text(coordinator, platform, key, attribute, code) for code in codes)


def code_text(
    coordinator: SmartBoilerCoordinator, platform: str, key: str, attribute: str, code: str
) -> str:
    """One code's text (``coded_text``)."""
    path = f"component.{DOMAIN}.entity.{platform}.{key}.state_attributes.{attribute}.state"
    return coordinator.texts.get(f"{path}.{code}", code)


def circuit_label(coordinator: SmartBoilerCoordinator, circuit_id: str) -> str:
    """P-73: a circuit as the options show it — its number in their list, as the circuit's form
    is titled — not its stored ID."""
    circuits = [circuit.circuit_id for circuit in coordinator.config.installation.circuits]
    return str(circuits.index(circuit_id) + 1) if circuit_id in circuits else circuit_id


def in_system_units(
    attributes: dict[str, Any], units: Mapping[str, tuple[str, int]], system: str
) -> dict[str, Any]:
    """I14.13: each attribute ``units`` names — by its own unit (°C a temperature, K a
    difference, kW/K per difference) and its decimals — in Home Assistant's unit ``system``, as
    Home Assistant's climate and weather entities give theirs; a list converted item by item.
    Home Assistant converts a sensor's state, never its attributes. In °C they stay as they are;
    an attribute not given stays out in °F too."""
    if system != FAHRENHEIT:
        return attributes
    shown = dict(attributes)
    for key, (unit, digits) in units.items():
        if key not in shown:
            continue
        value = shown[key]
        if isinstance(value, list):
            shown[key] = [_in_system_unit(item, unit, system, digits) for item in value]
        else:
            shown[key] = _in_system_unit(value, unit, system, digits)
    return shown


def _in_system_unit(value: Any, unit: str, system: str, digits: int) -> Any:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return value
    return round(to_shown(float(value), unit, system), digits)


class SmartBoilerEntity(CoordinatorEntity[SmartBoilerCoordinator]):
    """An entity of the plugin; ``circuit`` makes it one per circuit. No entity is a zone's
    (I8.1d): the zones are VT's."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: SmartBoilerCoordinator,
        key: str,
        *,
        circuit: str | None = None,
    ) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.key = key
        self.circuit = circuit
        self._attr_unique_id = f"{entry.entry_id}_{key}" + (f"_{circuit}" if circuit else "")
        self._attr_translation_key = key
        if circuit is not None:
            self._attr_translation_placeholders = {"circuit": circuit_label(coordinator, circuit)}
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Smart Boiler for Versatile Thermostat",
            model="Boiler monitor",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def system(self) -> str:
        """Home Assistant's temperature unit, °C or °F (I14.13)."""
        return system_unit(self.hass.config.units.temperature_unit)

    @property
    def available(self) -> bool:
        """The monitor's last refresh worked, and the entity's feature is not inactive (Y4)."""
        return super().available and feature_active(self.coordinator, self.key)


class ControlEntity(SmartBoilerEntity):
    """An entity showing control; it updates whenever control's status changes."""

    def __init__(
        self, coordinator: SmartBoilerCoordinator, key: str, *, circuit: str | None = None
    ) -> None:
        super().__init__(coordinator, key, circuit=circuit)
        control = coordinator.control
        if control is None:
            raise ValueError("control is not set up")
        self.control: ControlUnit = control

    @property
    def available(self) -> bool:
        """Available while the control unit runs, whatever the monitor's refresh does: the
        control switch must stop the plugin exactly when something is wrong (P-02) — and
        while its feature is not inactive (Y4)."""
        return not self.control.stopping and feature_active(self.coordinator, self.key)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.control.async_add_listener(self.async_write_ha_state))

    @callback
    def async_entity_id_changed(self, old_entity_id: str) -> None:
        """The user renamed the entity's ID: Home Assistant 2026.11 onward changes it in place
        rather than removing the entity and adding it again — for a class that defines this,
        until 2027.11; for every entity after. Nothing of the plugin is kept under the entity's
        ID (the control unit and the coordinator look it up by its unique ID), so nothing
        moves. Older versions never call it."""
        changed = getattr(super(), "async_entity_id_changed", None)
        if changed is not None:
            changed(old_entity_id)


# The demand's diagnostics change at nearly every step: shown, not recorded.
DEMAND_ATTRIBUTES = frozenset({"demand_count", "activation_at"})


def demand_attributes(status: ControlStatus) -> dict[str, Any]:
    """The rooms calling now, and when VT's central boiler's activation delay ends while it
    runs (I12)."""
    return {
        "demand_count": status.demand_count,
        "activation_at": _moment(status.activation_at),
    }


def _moment(t: float | None) -> str | None:
    return None if t is None else dt_util.utc_from_timestamp(t).isoformat()


# W33: the outdoor cut-off's figures on an entity: the threshold a temperature, the band a
# difference. Shown, not recorded; only the status is.
CUTOFF_ATTRIBUTES = frozenset(
    {"outdoor_cutoff_since", "outdoor_cutoff_threshold", "outdoor_cutoff_band"}
)
CUTOFF_UNITS = {"outdoor_cutoff_threshold": ("°C", 1), "outdoor_cutoff_band": ("K", 1)}
# The modes in which control writes to the boiler as it decides: only there does the cut-off
# hold heating off. Elsewhere — off, handed back, latched, waiting for data, the boiler's fault —
# its status says "would hold" at most, and nothing is held by it.
CUTOFF_HOLDING_MODES = frozenset({ControlMode.HEATING, ControlMode.IDLE, ControlMode.FALLBACK})


def cutoff_attributes(cutoff: CutoffState) -> dict[str, Any]:
    """W33: the outdoor cut-off as the Control state shows it — its status (while control does
    not control, ``holding`` reads "would hold"), since when it has had that status, the
    threshold and the band, the last two in °C and K (``CUTOFF_UNITS``); the value read and its
    source are the curve's own (``curve_outdoor_now``, ``outdoor_source``)."""
    return {
        "outdoor_cutoff": cutoff.status.value,
        "outdoor_cutoff_since": _moment(cutoff.since),
        "outdoor_cutoff_threshold": _round(cutoff.threshold),
        "outdoor_cutoff_band": _round(cutoff.band),
    }


def _round(value: float | None) -> float | None:
    """Two decimals in °C: a value stored from °F (69 °F is 20.56 °C) shows as it was given
    once ``in_system_units`` turns it back."""
    return None if value is None else round(value, 2)


def cutoff_holds(status: ControlStatus) -> bool:
    """W33: the outdoor cut-off holds heating off now — it holds, and control controls."""
    return status.cutoff.holding and status.mode in CUTOFF_HOLDING_MODES
