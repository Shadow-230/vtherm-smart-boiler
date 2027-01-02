"""Binary sensors: the signals' connection, the monitor's alarms, a long burn without warming,
the outdoor sensor's problem, control's own ("boiler gives no heat" among them) and its alarms.
An alarm exists only where its feature is not inactive (the missing-data rule, Y4)."""

from __future__ import annotations

import math
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity

# Its own module since Home Assistant 2026.10, where the package no longer re-exports it.
from homeassistant.components.binary_sensor.const import BinarySensorDeviceClass
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .control import ControlAlarm, control_alarms_for, not_closed
from .control_config import Topology, WritePath, hand_back_effect, wall_thermostat_applies
from .coordinator import SmartBoilerConfigEntry, SmartBoilerCoordinator
from .core.alarms import AlarmKind
from .core.hot_water_request import until
from .core.signal_check import OutdoorStatus, link_problems
from .core.signals import Signal
from .core.starts import StartsLook
from .core.valve_guard import shown_sum
from .core.why import WATER_OF
from .entity import (
    DEMAND_ATTRIBUTES,
    ControlEntity,
    SmartBoilerEntity,
    coded_text,
    cutoff_attributes,
    demand_attributes,
    feature_configured,
    in_system_units,
)
from .valve_writer import HeldValve

# Early warnings are advanced: created but hidden until the user shows them.
EARLY_WARNINGS = frozenset(
    {AlarmKind.PRESSURE_FALLING, AlarmKind.FLUE_GAS_RISING, AlarmKind.HYSTERESIS_DRIFT}
)


def _alarm_kinds(coordinator: SmartBoilerCoordinator) -> list[AlarmKind]:
    """The monitor's alarms whose feature the configuration does not leave inactive (Y4): the
    burns' need the flame (X8, R4), the "add water" one its threshold (Y1), the pressure trend
    the flame and flow too, the flue gas ones a condensing boiler, the hysteresis drift the
    flame, the flow and zones, the low-flow one its inputs (P-99), the circuit's only with a
    maximum (decision 10), the outdoor sensor's silence (W21) always — it needs VT's rooms, not a
    signal. The flue gas trend also needs the return, over which it is computed (P-85)."""
    trend = Signal.RETURN in coordinator.config.signals
    return [
        kind
        for kind in AlarmKind
        if feature_configured(coordinator, f"alarm_{kind.value}")
        and (trend or kind is not AlarmKind.FLUE_GAS_RISING)
    ]


PARALLEL_UPDATES = 0  # read from the coordinator: no update requests to limit


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SmartBoilerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities: list[BinarySensorEntity] = [ConnectionSensor(coordinator)]
    entities += [AlarmSensor(coordinator, kind) for kind in _alarm_kinds(coordinator)]
    if feature_configured(coordinator, "outdoor_sensor_problem"):
        entities.append(OutdoorSensorProblem(coordinator))
    if feature_configured(coordinator, "long_burn"):
        entities.append(LongBurnSensor(coordinator))
    if feature_configured(coordinator, "rooms_keep_calling"):
        entities.append(RoomsKeepCallingSensor(coordinator))
    request = coordinator.hot_water_request
    if request is not None and request.available:
        # I22.2: only where the boiler type heats hot water.
        entities.append(HotWaterRequestSensor(coordinator))
    if coordinator.control is not None:
        entities.append(ControlStateSensor(coordinator))  # control removed: its state goes
        entities.append(BoilerCalledSensor(coordinator))  # whether the boiler is called
        entities.append(NoHeatSensor(coordinator))  # "boiler gives no heat" (I12.9)
        # W33: the outdoor cut-off, only where control is set up and the option is on — none in
        # monitoring only, nor with the option off.
        cutoff = coordinator.control.options.loop.control.outdoor_cutoff
        if cutoff is not None and cutoff.on:
            entities.append(OutdoorCutoffSensor(coordinator))
        # W61: what the plugin holds back by itself, and why. There wherever control is set up (the
        # owner, 2027-01-01: whoever wants the reason reads it), also where no hold is switched on:
        # who picked it keeps it whatever is switched on or off later.
        entities.append(HeatingHeldSensor(coordinator))
        # W9: a valve held open for the boiler's pump, only where one may be.
        holds_valves = coordinator.control.holds_valves
        if holds_valves:
            entities.append(HeldValveSensor(coordinator))
        # Each path's own alarms (R15): the relay's only on the relay path, the boiler link's
        # and the missing confirmation not there; each only where its feature is not inactive.
        # W9: that of a valve not closed also while one of an earlier run is still to close.
        kinds = control_alarms_for(
            coordinator.control.options,
            holds_valves=holds_valves or bool(coordinator.valve_writer.held_valves),
        )
        entities += [
            ControlAlarmSensor(coordinator, kind)
            for kind in kinds
            if feature_configured(coordinator, f"alarm_{kind.value}")
        ]
    coordinator.expect_entities("binary_sensor", entities)
    async_add_entities(entities)


class ControlStateSensor(ControlEntity, BinarySensorEntity):
    """Whether control is on — the user's wish: control runs only while nothing blocks it
    (I11.3). It is switched in the plugin's settings ("Control mode", "Control on") by an
    administrator, and by automations (``vtherm_smart_boiler.set_control``); nothing on a
    dashboard switches it (the user's decisions of 2026-11-22). After a restart the wish comes
    back as the control store kept it; control then waits for its blockers (Home Assistant
    starting, missing data) to clear. No monitoring period holds it back (the user's decision
    of 2026-10-08): control may start from the first day. Nothing of the boiler diagnosis is
    shown here or read by control (I15.3). Its blockers, and the alarm that keeps it from
    writing, come with their text (P-39).
    """

    _unrecorded_attributes = frozenset({"blockers_text", "blocked_by_text"})

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "control")

    @property
    def is_on(self) -> bool:
        return self.control.enabled

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        status = self.control.status
        options = self.control.options
        effect = hand_back_effect(options)
        relay = options.write_path is WritePath.RELAY
        if relay:
            off_by = "relay"  # the relay switches the boiler off itself (X8)
        else:
            off_by = "heating_switch" if options.loop.ch_writes else "low_setpoint"
        return {
            "blockers": list(status.blockers),
            "blockers_text": self._text("blockers", status.blockers),
            # Decision 7 (Y1): an allowed alarm active while control is on keeps it from writing
            # — the lost boiler link, until it has been fresh for a minute.
            "blocked_by": list(status.blocked_by),
            "blocked_by_text": self._text("blocked_by", status.blocked_by),
            "hand_back_effect": None if effect is None else effect.value,
            # Who keeps frost protection now: VT, through the plugin, while it controls (I12.10),
            # else whoever the hand-back leaves the boiler with — after a stand-alone hand-back,
            # the boiler's own, if it has one (S-57).
            "frost_protection_by": status.frost_protection_by,
            # How "off" reaches the boiler: a heating switch or a relay really switches heating
            # off; a low setpoint may leave the boiler's CH pump running.
            "off_by": off_by,
            "allowed_services": sorted(f"{d}.{s}" for d, s in self.control.allowed_services),
            # The relay path (R15): controlled without confirmation where the relay reports no
            # state, without confirmation that the boiler heats where no proof is mapped.
            **({"confirmation": status.confirmation} if relay else {}),
            # SB-16: a stand-alone gateway drops the plugin's setpoint (CS) within about a
            # minute without Home Assistant, so an outage stops heating as a hand-back does.
            **(
                {"outage_effect": "heating_stops"}
                if not relay and options.topology is Topology.GATEWAY_STANDALONE
                else {}
            ),
            **self._wall_thermostat(),
        }

    def _text(self, attribute: str, codes: tuple[str, ...]) -> str:
        return coded_text(self.coordinator, "binary_sensor", "control", attribute, codes)

    def _wall_thermostat(self) -> dict[str, Any]:
        """With an OpenTherm thermostat on the gateway: the temperature it keeps after a
        hand-back, from the optional signal, and the warning — not mapped, unknown, or below
        18 °C, the WHO's lowest indoors (X6; 2026-11-30). Nothing where there is no such
        thermostat."""
        if not wall_thermostat_applies(self.control.options):
            return {}
        data = self.coordinator.data
        wall = None if data is None else data.wall_thermostat
        if wall is None:
            return {"wall_thermostat_setpoint": None, "wall_thermostat_warning": None}
        setpoint = None if wall.setpoint is None else round(wall.setpoint, 1)
        warning = None if wall.warning is None else wall.warning.value
        shown = {"wall_thermostat_setpoint": setpoint, "wall_thermostat_warning": warning}
        return in_system_units(shown, {"wall_thermostat_setpoint": ("°C", 1)}, self.system)


class ConnectionSensor(SmartBoilerEntity, BinarySensorEntity):
    """On while every mapped link signal (flame, flow) is known and fresh and, on the relay
    path, the relay is within reach; unknown with no link signal mapped and no relay (X8)."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "connection")

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.connected

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        problems = connection_problems(self.coordinator)
        return {
            "problems": problems,
            "problems_text": coded_text(
                self.coordinator, "binary_sensor", "connection", "problems", problems
            ),
        }


def connection_problems(coordinator: SmartBoilerCoordinator) -> list[str]:
    """What breaks the boiler link now: each link signal not known and fresh, and, on the relay
    path, the relay out of reach (``relay``)."""
    problems = [signal.value for signal in link_problems(coordinator.data.health)]
    control = coordinator.config.control
    relay = control.relay.entity if control.write_path == "relay" else None
    if relay is not None:
        state = coordinator.hass.states.get(relay)
        if state is None or state.state in ("unavailable", "unknown"):
            problems.append("relay")
    return problems


# I14.13: the alarms whose limit is a temperature (°C) or a difference (K), shown in Home
# Assistant's unit; the others' are bar, starts or a share.
ALARM_LIMIT_UNITS: dict[AlarmKind, tuple[str, int]] = {
    AlarmKind.FLUE_GAS_HIGH: ("°C", 1),
    AlarmKind.CIRCUIT_TOO_HOT: ("°C", 1),
    AlarmKind.FLUE_GAS_RISING: ("K", 2),
    AlarmKind.HYSTERESIS_DRIFT: ("K", 2),
}


class AlarmSensor(SmartBoilerEntity, BinarySensorEntity):
    """An alarm or early warning: on while active, unknown while it cannot be judged once its
    hour's hold is over (S-16) — never "OK" for want of data. Information only: the monitor's
    alarms never change control. The value it judged, which changes with every reading, is left
    to the diagnostics (P-72)."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: SmartBoilerCoordinator, kind: AlarmKind) -> None:
        super().__init__(coordinator, f"alarm_{kind.value}")
        self.kind = kind
        if kind in EARLY_WARNINGS:
            self._attr_entity_registry_visible_default = False

    @property
    def is_on(self) -> bool | None:
        alarm = self.coordinator.data.alarms.get(self.kind)
        return None if alarm is None else alarm.active

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        alarm = self.coordinator.data.alarms.get(self.kind)
        if alarm is None:
            return {}
        shown: dict[str, Any] = {
            "level": None if alarm.level is None else alarm.level.value,
            "limit": alarm.limit,
            "reason": alarm.reason,
        }
        if alarm.basis is not None:  # I13.5: the hysteresis drift's last day, or its weeks
            shown["basis"] = alarm.basis
        if (short := alarm.shortfall) is not None:  # I31.10: what a trend lacks to be judged
            shown |= {
                "samples": short.samples,
                "samples_needed": short.needed,
                "samples_window": short.window,
            }
            if short.hours is not None:
                shown["samples_hours"] = round(short.hours)
        if self.kind is AlarmKind.FREQUENT_STARTS:
            shown |= starts_attributes(self.coordinator.data.starts)
        if self.kind is AlarmKind.CIRCUIT_TOO_HOT:
            circuits = self.coordinator.circuits_too_hot
            if circuits is not None:  # W32: which of the circuits
                shown["circuits"] = circuits
        if self.kind is AlarmKind.OUTDOOR_SILENT:
            # W21: the outdoor sensors, since when VT's clock for them has stood, and the rooms
            # VT has cut so far.
            shown |= self.coordinator.outdoor_silent_attributes()
        unit = ALARM_LIMIT_UNITS.get(self.kind)
        return shown if unit is None else in_system_units(shown, {"limit": unit}, self.system)


def starts_attributes(look: StartsLook | None) -> dict[str, Any]:
    """I16.4: while frequent starts are raised, the starts of their window (in hours: 1 for the
    alarm, 3 for the warning) by trigger, the short calls from one or two rooms among VT's calls,
    and the likely cause — its text says what to look at; each ``None`` otherwise."""
    if look is None:
        return dict.fromkeys(("window_h", "starts_by_trigger", "short_calls", "cause"))
    split = look.split
    return {
        "window_h": round(look.window_s / 3600.0),
        "starts_by_trigger": {
            "call": split.call,
            "restart": split.restart,
            "hot_water": split.hot_water,
            "unknown": split.unknown,
            "interface_restart": split.interface_restart,  # I22.19
            "hold": split.hold,  # W61: after the plugin's own hold let go of wanted heat
            "pause": split.pause,  # W4: after the least pause, which kept wanted heat waiting
        },
        "short_calls": split.short_calls,
        "cause": None if look.cause is None else look.cause.value,
    }


class LongBurnSensor(SmartBoilerEntity, BinarySensorEntity):
    """G11 E: a long burn without warming — on while the flame has burnt 3 h with the rooms not
    warming as they should: the water too cool for the rooms short, one room not warming in an
    otherwise satisfied house (I16.1), the boiler at its power limit (a warning issue too), or
    the water too hot. Information only: control changes nothing for it beyond the comfort
    correction. The rooms perhaps cooled by a neighbour's window, and the windows pausing "the
    water too cool" (I16.1), show here, and the counts kept for 0.4's tuning."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "long_burn")

    @property
    def is_on(self) -> bool:
        return self.coordinator.long_run.found is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        link = self.coordinator.link
        run = self.coordinator.long_run
        named = run.rooms_named
        burning = run.burning_s
        several = self.coordinator.waters.several  # W32: only then is there a "whose water"
        return {
            **({WATER_OF: self.coordinator.water_name(run.group)} if several else {}),
            "reason": None if run.found is None else run.found.value,
            "rooms": link.zone_names(named),
            "zones": list(named),
            "neighbour_window": link.zone_names(run.neighbour_window),
            "paused": bool(run.paused_by),
            "paused_by": link.zone_names(run.paused_by),
            "burning_hours": None if burning is None else round(burning / 3600.0, 1),
            "kept": {
                key: round(value, 2) for key, value in self.coordinator.long_run_totals.items()
            },
        }


class RoomsKeepCallingSensor(SmartBoilerEntity, BinarySensorEntity):
    """I14.15: on while the same rooms stayed short for 6 h — below their setpoints, or at full
    demand — and the boiler never rested meanwhile (I20.1: nothing asking for heat for longer
    than one room-control period, ``core.stops``). Information only: the rooms do not get warm,
    so the boiler never rests; rooms taking turns name nothing. Unknown with the flame unknown,
    or the call not known enough to judge."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "rooms_keep_calling")

    @property
    def is_on(self) -> bool | None:
        stops = self.coordinator.data.stops
        if stops.stop.since_s is None:
            return None
        return bool(stops.rooms_keep_calling)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        stops = self.coordinator.data.stops
        since = stops.stop.since_s
        named = stops.rooms_keep_calling
        return {
            "rooms": [self.coordinator.link.zone_name(zone) for zone in named],
            "zones": list(named),
            "burning_hours": None if since is None else round(since / 3600.0, 1),
        }


class OutdoorSensorProblem(SmartBoilerEntity, BinarySensorEntity):
    """On when the boiler's outdoor sensor disagrees with the weather entity or is stuck."""

    _unrecorded_attributes = frozenset({"mean_difference"})
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_registry_visible_default = False

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "outdoor_sensor_problem")

    @property
    def is_on(self) -> bool | None:
        check = self.coordinator.outdoor_check(self.coordinator.data.now)
        if check is None:
            return None
        status = check.status
        if status is OutdoorStatus.UNKNOWN:
            return None
        return status is not OutdoorStatus.OK

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        check = self.coordinator.outdoor_check(self.coordinator.data.now)
        if check is None:
            return {}
        attributes = {"status": check.status.value, "mean_difference": check.mean_difference}
        return in_system_units(attributes, {"mean_difference": ("K", 2)}, self.system)


class BoilerCalledSensor(ControlEntity, BinarySensorEntity):
    """On while the plugin calls the boiler for space heating — VT's frost protection included,
    as VT calls for it (the user's decisions of 2026-10-14); off while it controls
    the boiler and does not call it; unknown while it does not control it, or cannot tell yet.
    Why not, and the rooms calling, in its attributes."""

    _unrecorded_attributes = DEMAND_ATTRIBUTES

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "boiler_called")

    @property
    def is_on(self) -> bool | None:
        return self.control.status.boiler_called

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        status = self.control.status
        return {"call_reason": status.call_reason, **demand_attributes(status)}


class NoHeatSensor(ControlEntity, BinarySensorEntity):
    """I12.9 (the user's decision of 2026-11-25): one house-wide "boiler gives no heat" signal —
    on while the boiler gives the rooms no heat now, off while it does as far as the plugin
    drives it — with its ``reason``. The user picks it in SmartPI 1.0's "heating unavailable"
    input, which counts only "on" (``learning_block.py``, ``dev-1.0``), or uses it in an
    automation. Unavailable while control is switched off, and while it cannot be told yet. No
    device class: a signal for automations, not a problem. W64: with "Count the boiler's own
    pauses" on, ``boiler_pauses`` says whether the pump's signal is believed yet, so whether the
    boiler's own pauses are told."""

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "no_heat")

    @property
    def available(self) -> bool:
        return super().available and self.control.status.no_heat.on is not None

    @property
    def is_on(self) -> bool | None:
        return self.control.status.no_heat.on

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        status = self.control.status
        reason = status.no_heat.reason
        shown: dict[str, Any] = {"reason": None if reason is None else reason.value}
        if status.boiler_pauses is not None:  # W64: only with the switch on
            shown["boiler_pauses"] = status.boiler_pauses
        return shown


class OutdoorCutoffSensor(ControlEntity, BinarySensorEntity):
    """W33 (the owner's decisions of 2026-12-18): "Outdoor cut-off" — on while control holds central
    heating off because the outdoor temperature is above the threshold (``core.outdoor_cutoff``),
    whatever VT calls; off otherwise, also while control does not control the boiler (its Control
    state then says "would hold"). Its attributes: the status, since when it has had it, the
    threshold and the band, the outdoor value read and where it comes from. No device class: a
    signal for automations and the page, not a problem. It exists only where control is set up
    and the option is on."""

    _unrecorded_attributes = frozenset({"since", "threshold", "band", "outdoor", "source"})

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "outdoor_cutoff")

    @property
    def is_on(self) -> bool:
        # The rule control's step applied (``ControlStatus.cutoff_holds``), the one the history's
        # ``outdoor_cutoff`` series and the journal read: off before the first step.
        return self.control.status.cutoff_holds

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        cutoff = self.control.status.cutoff  # None before control's first step
        shown = cutoff_attributes(cutoff)
        value = None if cutoff is None else cutoff.value
        source = None if cutoff is None else cutoff.source
        attributes = {
            "status": shown["outdoor_cutoff"],
            "since": shown["outdoor_cutoff_since"],
            "threshold": shown["outdoor_cutoff_threshold"],
            "band": shown["outdoor_cutoff_band"],
            "outdoor": None if value is None else round(value, 2),
            "source": None if source is None else source.value,
        }
        return in_system_units(
            attributes,
            {"threshold": ("°C", 1), "band": ("K", 1), "outdoor": ("°C", 1)},
            self.system,
        )


def _finite(value: float | None) -> float | None:
    """A number as an attribute: none for a value that is not a finite number, so the state stays
    valid JSON."""
    return value if value is not None and math.isfinite(value) else None


class HeatingHeldSensor(ControlEntity, BinarySensorEntity):
    """W61: "Heating held" — on while the plugin itself keeps the rooms' heat back, whether or not
    VT calls: the least pause after heating (W4), too few open valves, a room too small to heat
    alone that waits for others (W66), a valve that cannot be read, the outdoor cut-off, or only
    valves held open for the boiler's pump left to call (W9) (``reason``). Off while it holds
    nothing, one of VT's activation delays before a pause ends (``may_start`` stays false until
    then), and while it does not set the boiler's heating: switched
    off, handed back, latched, the boiler's own fault. Unavailable while it does not know — before
    control's first step, after a failed one, while control waits for data —, never off then, as
    other plugins act on it. ``may_start``: whether VT's call would heat the rooms now; the rest
    is the limit of open valves as control acts on it: ``openings_sum`` is the sum that counts, so
    0 where only rooms too small to heat alone are open, but while too few valves are open whatever
    the marks, the sum with those rooms in full (``GuardState.told_pct``). ``limits_lifted_by``
    (W67): the thermostats of the rooms near freezing that lift the limit and the marks now, empty
    where none does, and while control does not set the boiler's heating. No device class: a signal
    for automations, not a problem. It exists wherever control is set up; with no hold switched on
    it is off."""

    _unrecorded_attributes = frozenset(
        {
            "may_start",
            "start_above",
            "stop_below",
            "openings_sum",
            "openings_not_known",
            "limits_lifted_by",
        }
    )

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "heating_held")

    @property
    def available(self) -> bool:
        return super().available and self.control.status.held_known

    @property
    def is_on(self) -> bool:
        return self.control.status.held is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        status = self.control.status
        guard = status.guard
        # With the limit off there is no sum, and nothing that could not be read.
        followed = guard is not None and guard.start is not None
        lifted = self.control.limits_lifted_by
        return {
            "reason": None if status.held is None else status.held.value,
            "may_start": status.may_start,
            "start_above": None if guard is None else _finite(guard.start),
            "stop_below": None if guard is None else _finite(guard.stop),
            "openings_sum": None if guard is None else shown_sum(guard.told_pct),
            "openings_not_known": len(guard.not_known) if guard is not None and followed else None,
            "limits_lifted_by": None if lifted is None else list(lifted),
        }


class HeldValveSensor(ControlEntity, BinarySensorEntity):
    """W9 (R41): "Valve held open" — on while the plugin holds a room's valve open for the boiler's
    pump, or is still closing it and in time (one that did not close is the alarm's); with the
    rooms, the valves and since when the first of them is held, and the rooms' thermostats, each
    once (``zones``): the page tells two of one name apart by them. For a zone algorithm that should
    not learn meanwhile (SmartPI's "disturbance"). No device class: a signal, not a problem. It
    exists only where a valve may be held (``ControlUnit.holds_valves``)."""

    # For the page now; the recorder keeps the rooms' names.
    _unrecorded_attributes = frozenset({"zones"})

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "valve_held")

    def _held(self) -> tuple[HeldValve, ...]:
        return self.control.status.held_valves.for_pump

    @property
    def is_on(self) -> bool:
        return bool(self._held())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        held = self._held()
        rooms, valves = self.control.named([(one.room_id, one.valve) for one in held])
        return {
            "rooms": rooms,
            "valves": valves,
            "zones": list(dict.fromkeys(one.room_id for one in held)),
            "since": _moment(min((one.since for one in held), default=None)),
        }


class ControlAlarmSensor(ControlEntity, BinarySensorEntity):
    """A control alarm: a write failed or was ignored from the start, commands keep getting lost,
    the boiler's confirmation is missing, another controller changed a value, a hand-back failed,
    the boiler link was lost, control stopped on an internal error, a room is near freezing
    while a hand-back that stops heating holds, no zone answers, or VT's decision is unknown.
    "Write ignored" and "confirmation missing" name their targets; "outdoor sensor left out" says
    why and since when (W40), "circuit mixed by the boiler given back" why (W32), and "heating
    locked: a valve cannot be read" the rooms, valves and circuits it is about (W61), as "a held
    valve did not close" its rooms and valves (W9), all empty while it is off."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: SmartBoilerCoordinator, kind: ControlAlarm) -> None:
        super().__init__(coordinator, f"alarm_{kind.value}")
        self.kind = kind

    @property
    def is_on(self) -> bool | None:
        status = self.control.status
        if self.kind in status.unknown_alarms:
            return None  # it cannot be judged, its hour's hold over (S-16)
        return self.kind in status.alarms

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        status = self.control.status
        if self.kind is ControlAlarm.WRITE_IGNORED:
            return {"targets": list(status.ignored_targets)}
        if self.kind is ControlAlarm.CONFIRMATION_MISSING:
            return {"targets": list(status.unconfirmed_targets)}
        if self.kind is ControlAlarm.OUTDOOR_SENSOR_SUSPECT:
            on = self.kind in status.alarms
            return {
                "reason": status.outdoor_left_out if on else None,
                "since": _moment(status.outdoor_left_out_since) if on else None,
            }
        if self.kind is ControlAlarm.SECOND_CIRCUIT_LOST:
            shown = status.second_circuit if self.kind in status.alarms else None
            return {"status": None if shown is None else shown.get("fault")}
        if self.kind is ControlAlarm.VALVES_NOT_KNOWN:
            told = self.control.lock_told if self.kind in status.alarms else None
            return {
                "rooms": [] if told is None else list(told.rooms),
                "valves": [] if told is None else list(told.valves),
                "circuits": [] if told is None else list(told.circuits),
            }
        if self.kind is ControlAlarm.VALVE_NOT_CLOSED:
            stuck, shut_late = not_closed(status.held_valves)
            rooms, valves = self.control.named([*stuck, *shut_late])
            return {"rooms": rooms, "valves": valves}
        return None


# -- I22.2 (agent A): the hot-water request ---------------------------------------------------


class HotWaterRequestSensor(SmartBoilerEntity, BinarySensorEntity):
    """I22.2: "Hot water: heat-now request" — on while a request is on. The user's automation
    triggers on it and makes the boiler heat its hot water its own way; the plugin turns it off
    once "hot water active" turns on, or after 5 minutes, and never on again after a restart. Its
    attributes: when it was asked and until when, and how the last one ended. It writes its state
    at once at each change, whatever the monitor's refresh does."""

    def __init__(self, coordinator: SmartBoilerCoordinator) -> None:
        super().__init__(coordinator, "hot_water_request")
        runner = coordinator.hot_water_request
        if runner is None:
            raise ValueError("the hot-water request is not set up")
        self.runner = runner

    @property
    def available(self) -> bool:
        return True  # the plugin's own state, not a reading

    @property
    def is_on(self) -> bool:
        return self.runner.state.on

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        state = self.runner.state
        last = state.last
        return {
            "asked_at": _moment(state.asked_at),
            "until": _moment(until(state)),
            "last_outcome": None if last is None else last.outcome.value,
            "last_asked_at": None if last is None else _moment(last.asked_at),
            "last_ended_at": None if last is None else _moment(last.ended_at),
            "last_charge_at": None if last is None else _moment(last.charge_at),
        }

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.runner.async_add_listener(self._changed))

    @callback
    def _changed(self) -> None:
        self.async_write_ha_state()

    @callback
    def async_entity_id_changed(self, old_entity_id: str) -> None:
        """The user renamed the entity's ID: Home Assistant 2026.11 onward changes it in place.
        Nothing of the request is kept under the entity's ID, so nothing moves; older versions
        never call it."""
        changed = getattr(super(), "async_entity_id_changed", None)
        if changed is not None:
            changed(old_entity_id)


def _moment(t: float | None) -> str | None:
    return None if t is None else dt_util.utc_from_timestamp(t).isoformat()


# -- end of I22.2 ---------------------------------------------------------------------------------
