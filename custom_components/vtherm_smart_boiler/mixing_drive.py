"""I28.4: the mixing valves the plugin runs, in Home Assistant — reading each circuit's mixed water
and its drive's entity, and writing what the pure laws in ``core.mixing`` decide.

Every step (``MixingDrives.async_step``), for each circuit behind a mixing valve the plugin runs:
the mixed water's sensor is read as every water sensor is (°F converted, outside −20–110 °C
unknown) and judged by the boiler's flow's age limit (one freshness rule); its safety follows
(``core.mixing.follow_safety``). While control holds the boiler, drive A writes the circuit's target
to its controller — a ``number``'s or ``input_number``'s value, a ``climate``'s temperature — in
the entity's own unit, within its limits and on its step; drive B writes a position, 0–100 %, to a
``number`` or a ``valve``. In the recognition period nothing new is written; a safety close goes
out whenever the drive holds the valve. Control no longer holding the boiler hands each drive back
once: A puts back the target found before control, B leaves the valve closed. What a drive holds
is stored with the control state, so a restart hands back what the last run took. A write that
fails is retried at the next step and shown (``drive_failed``); it never stops the boiler's control.
W41: where the valve cannot be closed — a controller whose lowest is above the circuit's maximum, a
position valve the close does not reach while the sensor is lost —, the boiler's water is held at
the circuit's maximum (``core.mixing.WaterHold``) as where the valve does not close.
W60: a position valve's safety close is always sent, and again while it lasts; one that failed goes
out once the valve is there again, its circuit calling for nothing by then too. The water is held
so too where the valve's last known position is still open minutes after it, the sensor lost.
W58: before the decision, ``MixingDrives.ready`` tells which valves can follow the boiler's setpoint
going up at once; the step that does so hands it here, and drive B takes its valve to X. While hot
water takes the heat from the rooms, drive B holds its valve back (``core.mixing.drive_valve``).
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from homeassistant.core import Context, HomeAssistant, State

from .control_config import MixingOptions
from .core.controller import MixingNeed
from .core.installation import MixingDrive
from .core.mixing import (
    VALVE_CLOSED,
    VALVE_OPEN,
    DriveState,
    EntityLimits,
    MixingCircuit,
    Safety,
    SafetyCause,
    TargetDrive,
    ValveDrive,
    WaterHold,
    WaterStep,
    can_take,
    cannot_close,
    drive_target,
    drive_valve,
    follow_safety,
    follow_target_hold,
    follow_valve_hold,
    hand_back_target,
    hand_back_valve,
    target_wanted,
    told_temperature,
    unwritten_valve,
)
from .failed_reads import count_failed
from .transport.entities import read_temperature, unitless
from .transport.writers import WRITE_TIMEOUT_S
from .units import celsius_to, parse_number, temperature_to_celsius

_LOGGER = logging.getLogger(__name__)

# The second stage's finding: the valve does not close (``core.mixing.Safety.stuck``), or cannot be
# told to (``core.mixing.WaterHold``, W41).
VALVE_NOT_CLOSING = "valve_not_closing"
# What each drive's entity may be (the form's filters, checked again at the save).
TARGET_DOMAINS = ("number", "input_number", "climate")
VALVE_DOMAINS = ("number", "valve")
# ``valve``'s feature that takes a position (Home Assistant's ``ValveEntityFeature.SET_POSITION``).
VALVE_SET_POSITION = 4
_SERVICES = {
    "number": ("set_value", "value"),
    "input_number": ("set_value", "value"),
    "climate": ("set_temperature", "temperature"),
    "valve": ("set_valve_position", "position"),
}


def drive_services(options: tuple[MixingOptions, ...]) -> set[tuple[str, str]]:
    """The services the drives may call, from the options alone."""
    found: set[tuple[str, str]] = set()
    for mixing in options:
        domain = _domain(mixing.entity)
        if domain in _SERVICES:
            found.add((domain, _SERVICES[domain][0]))
    return found


def _domain(entity_id: str | None) -> str:
    return "" if not entity_id else entity_id.split(".", 1)[0]


def _unit(hass: HomeAssistant, state: State) -> str | None:
    """The unit a target entity's values are in: a climate's are in Home Assistant's own."""
    if state.domain == "climate":
        return str(hass.config.units.temperature_unit)
    unit = state.attributes.get("unit_of_measurement")
    return unit if isinstance(unit, str) else None


def _celsius(hass: HomeAssistant, state: State, raw: object) -> float | None:
    number = parse_number(raw)
    if number is None:
        return None
    return temperature_to_celsius(number, _unit(hass, state), unitless(hass))


def target_limits(hass: HomeAssistant, entity_id: str) -> EntityLimits:
    """What a target entity takes, in °C: its lowest, its highest and its step (a °F step in
    kelvin); unknown where it does not tell, or tells it in a unit that is no temperature."""
    state = hass.states.get(entity_id)
    if state is None:
        return EntityLimits()
    keys = (
        ("min_temp", "max_temp", "target_temp_step")
        if state.domain == "climate"
        else ("min", "max", "step")
    )
    low, high = (_celsius(hass, state, state.attributes.get(key)) for key in keys[:2])
    step = parse_number(state.attributes.get(keys[2]))
    zero, one = (celsius_to(v, _unit(hass, state), unitless(hass)) for v in (0.0, 1.0))
    if step is not None and zero is not None and one is not None and step > 0:
        step = step / (one - zero)
    else:
        step = None
    return EntityLimits(low, high, step)


def target_read(hass: HomeAssistant, entity_id: str) -> float | None:
    """A target entity's own value now, in °C: a number's state, a climate's temperature."""
    state = hass.states.get(entity_id)
    if state is None:
        return None
    raw = state.attributes.get("temperature") if state.domain == "climate" else state.state
    return _celsius(hass, state, raw)


def target_cannot_take(hass: HomeAssistant, entity_id: str, maximum: float) -> bool:
    """A target entity that cannot take the circuit's water: not there; its unit no temperature;
    or its lowest above the circuit's maximum — nothing at or below it could be written."""
    state = hass.states.get(entity_id)
    if state is None or state.domain not in TARGET_DOMAINS:
        return True
    unit = _unit(hass, state)
    if celsius_to(0.0, unit, unitless(hass)) is None:
        return True
    limits = target_limits(hass, entity_id)
    return limits.low is not None and limits.low > maximum


def valve_cannot_take(hass: HomeAssistant, entity_id: str) -> bool:
    """A valve entity that cannot take a position from 0 to 100 %: not there; a ``valve`` without
    a position; a ``number`` whose range leaves out 0 or 100, or in a unit other than %."""
    state = hass.states.get(entity_id)
    if state is None or state.domain not in VALVE_DOMAINS:
        return True
    if state.domain == "valve":
        features = state.attributes.get("supported_features")
        return not isinstance(features, int) or not features & VALVE_SET_POSITION
    unit = state.attributes.get("unit_of_measurement")
    low = parse_number(state.attributes.get("min"))
    high = parse_number(state.attributes.get("max"))
    if unit not in (None, "", "%"):
        return True
    return low is None or high is None or low > VALVE_CLOSED or high < VALVE_OPEN


def valve_read(hass: HomeAssistant, entity_id: str) -> float | None:
    """A valve's position now, %: a ``valve``'s ``current_position``, a ``number``'s state."""
    state = hass.states.get(entity_id)
    if state is None:
        return None
    raw = state.attributes.get("current_position") if state.domain == "valve" else state.state
    return parse_number(raw)


@dataclass(frozen=True, slots=True)
class LeftValve:
    """W42: a mixing valve the plugin still held as its last run ended, and that no circuit of the
    settings takes back: nobody hands it back, so the user is told. ``drive``: ``None`` where the
    record names none this version knows; ``found``: A, the target before control, °C, capped at
    the circuit's maximum stored with it (``core.mixing.told_temperature``) — ``None`` where
    either is not known, so the notice names no temperature."""

    entity: str
    drive: MixingDrive | None
    found: float | None


def split_stored(
    raw: object, options: tuple[MixingOptions, ...]
) -> tuple[dict[str, Any], tuple[LeftValve, ...]]:
    """W42: the holds the last run stored (``MixingDrives.stored``), read against the circuits
    control will drive (``options``): the records of a complete circuit with the same ID, entity
    and drive, as stored — that circuit's drive takes them back —, then every other one, to be
    told, with what its target may be told as: its ``found`` never above its own ``maximum``,
    not known where either cannot be read (a record of an earlier version has no maximum). A
    record that names no entity cannot be told: logged and dropped."""
    if not isinstance(raw, Mapping):
        if raw is not None:
            _LOGGER.warning("Ignoring stored mixing valves that are not a mapping")
        return {}, ()
    drives = {m.circuit_id: m for m in options if m.complete}
    kept: dict[str, Any] = {}
    left: list[LeftValve] = []
    for key, record in raw.items():
        entity = record.get("entity") if isinstance(record, Mapping) else None
        if not isinstance(record, Mapping) or not isinstance(entity, str) or not entity:
            _LOGGER.warning("Ignoring a stored mixing valve that names no entity: %s", key)
            continue
        circuit_id = str(key)
        drive = _drive_of(record.get("drive"))
        mixing = drives.get(circuit_id)
        same = mixing is not None and mixing.entity == entity and mixing.drive is drive
        if same and drive is not None:
            kept[circuit_id] = dict(record)
        else:
            found = parse_number(record.get("found"))
            left.append(LeftValve(entity, drive, told_temperature(found, record.get("maximum"))))
    return kept, tuple(left)


def _drive_of(raw: object) -> MixingDrive | None:
    try:
        return MixingDrive(raw) if isinstance(raw, str) else None
    except ValueError:
        return None


@dataclass(frozen=True, slots=True)
class _BoilerNow:
    """What the boiler does at this step, for the valves' loops: whether it is commanded to heat,
    its measured water, its setpoint going up at once, and hot water taking the heat (W58,
    ``core.mixing.drive_valve``); the setpoint commanded, and whether hot water is still
    believed."""

    heating: bool
    flow: float | None
    step: WaterStep | None
    hot_water: bool
    setpoint: float | None
    hot_water_believed: bool


@dataclass
class _Circuit:
    """One circuit's drive at run time."""

    options: MixingOptions
    circuit: MixingCircuit
    safety: Safety = field(default_factory=Safety)
    target: TargetDrive = field(default_factory=TargetDrive)
    valve: ValveDrive = field(default_factory=ValveDrive)
    mixed: float | None = None
    state: DriveState = DriveState.OFF
    command: float | None = None  # what the drive last wrote: °C (A) or % (B)
    read_back: float | None = None  # what the entity shows now: °C (A) or % (B)
    failed: bool = False  # the last write failed: retried at the next step
    target_now: float | None = None  # the circuit's target at the last step, °C
    hold: WaterHold = field(default_factory=WaterHold)  # W41: the boiler's water held
    unsent: bool = False  # B: the safety close was tried and has not gone out; no failed repeat

    @property
    def holding(self) -> bool:
        return self.target.holding or self.valve.holding

    @property
    def not_closing(self) -> bool:
        """The valve does not close, or cannot be told to: the boiler's water is held."""
        return self.safety.stuck or self.hold.held


def _rule_shown(c: _Circuit) -> str | None:
    """W58: which rule holds B's valve (``core.mixing.ValveRule``), only while its loop runs: a
    drive kept through another state — not controlled now, the recognition period — still has the
    rule of its last step."""
    runs = c.state in (DriveState.REGULATING, DriveState.FULL_OPEN)
    return c.valve.rule.value if runs and c.valve.rule is not None else None


class MixingDrives:
    """The mixing valves one control unit runs. ``max_age``: the boiler's flow's age limit now
    (one freshness rule), by which the mixed water is judged."""

    def __init__(
        self,
        hass: HomeAssistant,
        options: tuple[MixingOptions, ...],
        circuits: tuple[MixingCircuit, ...],
        max_age: Callable[[], float | None],
    ) -> None:
        self._hass = hass
        self._max_age = max_age
        by_id = {c.circuit_id: c for c in circuits}
        self._circuits = {
            m.circuit_id: _Circuit(m, by_id[m.circuit_id])
            for m in options
            if m.circuit_id in by_id and m.complete
        }
        self.took = False  # a drive took its entity this step: the store saves at once
        # W42: stored holds no circuit here takes back, told or not: stored again, to be told
        # again at the next start, until the user confirms the notice (``forget_left``).
        self._untold: dict[str, Any] = {}

    @property
    def configured(self) -> bool:
        return bool(self._circuits)

    @property
    def holding(self) -> bool:
        return bool(self.held)

    @property
    def held(self) -> frozenset[str]:
        """The circuits whose drive holds its entity: the control state is saved as they change."""
        return frozenset(cid for cid, c in self._circuits.items() if c.holding)

    @property
    def closed(self) -> frozenset[str]:
        """The circuits whose valve is closed for safety now (``ControlInputs.mixing_closed``)."""
        return frozenset(cid for cid, c in self._circuits.items() if c.safety.closes)

    @property
    def capped(self) -> dict[str, float]:
        """The circuits whose valve does not close, or cannot be told to, with their maximum: the
        boiler's water is capped at it (``ControlInputs.mixing_capped``, the second stage)."""
        return {cid: c.circuit.maximum for cid, c in self._circuits.items() if c.not_closing}

    def ready(self, now: float, *, flow: float | None, hot_water: bool) -> frozenset[str]:
        """W58: the circuits whose valve can take X now, so that the boiler's setpoint may go up at
        once beside them (``ControlInputs.mixing_ready``). ``flow``: the boiler's measured water,
        fresh; ``hot_water``: made now or just before — its heat still comes, so none can."""
        if hot_water:
            return frozenset()
        return frozenset(cid for cid, c in self._circuits.items() if self._can_take(c, now, flow))

    def _can_take(self, c: _Circuit, now: float, flow: float | None) -> bool:
        """W58: one circuit's valve, as the last step left it, with the mixed water of now: run by
        its position, there, its last write good, not closed for safety — nor about to be. Whether
        its circuit claims water is the last step's: its loop has moved since it was closed."""
        entity = c.options.entity
        assert entity is not None  # a complete circuit has one
        if c.circuit.drive is MixingDrive.TARGET or c.failed or self._out_of_reach(entity):
            return False
        mixed = self._mixed(c, now)
        safety = follow_safety(c.safety, mixed, c.circuit.maximum, now)
        if c.safety.closes or safety.closes or c.target_now is None:
            return False
        claims = c.valve.error is not None
        return can_take(
            c.valve, target=c.target_now, mixed=mixed, flow=flow, claims=claims, now=now
        )

    def cannot_close(self) -> dict[str, float]:
        """W41: the circuits whose controller cannot close now — its lowest above the circuit's
        maximum —, with that lowest in °C."""
        found: dict[str, float] = {}
        for cid, c in self._circuits.items():
            limits = self._limits(c)
            if limits is None or limits.low is None:
                continue
            if cannot_close(limits, c.circuit.maximum):
                found[cid] = limits.low
        return found

    def _limits(self, c: _Circuit) -> EntityLimits | None:
        """What A's controller takes now; ``None`` for B's valve."""
        if c.circuit.drive is not MixingDrive.TARGET:
            return None
        assert c.options.entity is not None  # a complete circuit has one
        return target_limits(self._hass, c.options.entity)

    def safety_alarms(self) -> set[str]:
        """What the safety finds now, of every circuit — the control alarms it raises: the mixed
        water too hot (``too_hot``), its sensor lost (``sensor_lost``), the valve not closing
        (``valve_not_closing``)."""
        found: set[str] = set()
        for c in self._circuits.values():
            if c.safety.tripped:
                found.add(SafetyCause.TOO_HOT.value)
            if c.safety.lost:
                found.add(SafetyCause.SENSOR_LOST.value)
            if c.not_closing:
                found.add(VALVE_NOT_CLOSING)
        return found

    def status(self) -> tuple[dict[str, Any], ...]:
        """Each circuit as Control state shows it (I28.5)."""
        return tuple(
            {
                "circuit": cid,
                "drive": c.circuit.drive.value,
                "target": None if c.target_now is None else round(c.target_now, 1),
                "mixed_water": None if c.mixed is None else round(c.mixed, 1),
                "command": None if c.command is None else round(c.command, 1),
                "read_back": None if c.read_back is None else round(c.read_back, 1),
                "state": c.state.value,
                "safety": None if c.safety.cause is None else c.safety.cause.value,
                "valve_not_closing": c.not_closing,
                "drive_failed": c.failed,
                "rule": _rule_shown(c),
            }
            for cid, c in self._circuits.items()
        )

    # --- one step ------------------------------------------------------------------------

    def _mixed(self, c: _Circuit, now: float) -> float | None:
        sensor = c.options.sensor
        assert sensor is not None  # a complete circuit has one
        reading = read_temperature(self._hass, sensor)
        if not reading.is_fresh(now, self._max_age()):
            return None
        return None if reading.value is None else float(reading.value)

    async def async_step(
        self,
        now: float,
        needs: tuple[MixingNeed, ...],
        *,
        controlling: bool,
        deciding: bool,
        recognition: bool,
        heating: bool,
        flow: float | None = None,
        step: WaterStep | None = None,
        hot_water: bool = False,
        setpoint: float | None = None,
        hot_water_believed: bool = True,
    ) -> None:
        """One step. ``controlling``: control holds the boiler — else each drive hands back;
        ``deciding``: control gave a command this step (a stale step gives none: nothing new);
        ``recognition``: nothing new is written; ``heating``: the boiler is commanded on (B holds
        its valve otherwise). W58, for B: ``flow``, the boiler's measured water, fresh; ``step``,
        its setpoint going up at once at this step; ``hot_water``, taking the heat from the rooms
        now or just before; ``setpoint``, the one this step commands; ``hot_water_believed``, false
        once hot water has lasted too long to be believed."""
        boiler = _BoilerNow(heating, flow, step, hot_water, setpoint, hot_water_believed)
        by_id = {need.circuit_id: need for need in needs}
        self.took = False
        for cid, c in self._circuits.items():
            c.mixed = self._mixed(c, now)
            c.safety = follow_safety(c.safety, c.mixed, c.circuit.maximum, now)
            need = by_id.get(cid)
            if need is not None:
                c.target_now = need.target
            c.read_back = self._read_back(c)
            if not controlling:
                await self._async_hand_back(c)
                continue
            if c.safety.closes and c.holding:
                await self._async_drive(c, need, now, boiler)  # a safety close never waits
            elif recognition or not deciding or need is None:
                c.state = DriveState.RECOGNITION if recognition else c.state
            else:
                await self._async_drive(c, need, now, boiler)
            self._follow_hold(c, now)

    def _follow_hold(self, c: _Circuit, now: float) -> None:
        """W41: whether the boiler's water is held at the circuit's maximum from the next step on,
        control holding the boiler: A by the controller's range and the target it showed as the
        step began, B by its close gone out or not and the last position it reported while the
        drive holds it."""
        if not c.safety.closes:
            c.unsent = False
        limits = self._limits(c)
        if limits is None:
            shown = c.read_back if c.valve.holding else None
            c.hold = follow_valve_hold(c.hold, c.safety, unsent=c.unsent, shown=shown, now=now)
            return
        c.hold = follow_target_hold(
            c.hold,
            c.safety,
            mixed=c.mixed,
            shown=c.read_back,
            maximum=c.circuit.maximum,
            blocked=cannot_close(limits, c.circuit.maximum),
        )

    def _read_back(self, c: _Circuit) -> float | None:
        entity = c.options.entity
        assert entity is not None  # a complete circuit has one
        if c.circuit.drive is MixingDrive.TARGET:
            return target_read(self._hass, entity)
        return valve_read(self._hass, entity)

    async def _async_drive(
        self, c: _Circuit, need: MixingNeed | None, now: float, boiler: _BoilerNow
    ) -> None:
        target = c.circuit.maximum if need is None else need.target
        closed = c.safety.closes
        entity = c.options.entity
        assert entity is not None  # a complete circuit has one
        if c.circuit.drive is MixingDrive.TARGET:
            limits = target_limits(self._hass, entity)
            wanted = target_wanted(
                target, c.circuit.maximum, limits, closed=closed, shown=c.read_back
            )
            urgent = closed or (c.target.written or 0.0) > c.circuit.maximum
            drive, value = drive_target(
                c.target,
                wanted,
                now,
                found=c.read_back,
                read_back=c.read_back,
                step=limits.step,
                urgent=urgent,
            )
            if wanted is None or cannot_close(limits, c.circuit.maximum):
                c.state = DriveState.NO_VALUE  # its lowest written at a close closes no valve
            else:
                c.state = DriveState.SAFETY if closed else DriveState.REGULATING
            took = not c.target.holding and drive.holding
            if value is None or await self._async_write(c, entity, value, limits):
                c.target = drive
                self.took = self.took or took
                c.command = drive.written
            return
        claims = need is not None and need.claims
        valve, position = drive_valve(
            c.valve,
            target=target,
            maximum=c.circuit.maximum,
            mixed=c.mixed,
            claims=claims,
            closed=closed,
            heating=boiler.heating,
            now=now,
            step=boiler.step,
            flow=boiler.flow,
            hot_water=boiler.hot_water,
            owed=c.failed and not self._out_of_reach(entity),
            setpoint=boiler.setpoint,
            hot_water_believed=boiler.hot_water_believed,
        )
        c.state = valve.state
        took = not c.valve.holding and valve.holding
        sent = position is None or await self._async_write(c, entity, position, None)
        # W60: a failed repeat of a close that did go out holds no water by itself
        c.unsent = closed and not sent and c.valve.position != VALVE_CLOSED
        if sent:
            c.valve = valve
            self.took = self.took or took
            c.command = valve.position
        else:
            c.valve = unwritten_valve(c.valve, valve)  # W58: X is tried again while it stands

    async def _async_hand_back(self, c: _Circuit, timeout_s: float = WRITE_TIMEOUT_S) -> None:
        """Hand one drive back, once: A's target found put back, inside its controller's range,
        B's valve left closed. A write that fails keeps it held, tried again at the next step —
        and so does a controller out of reach whose range is wrong (W41): whether its lowest is
        to be written is known only once it shows its target again."""
        c.state = DriveState.OFF
        c.hold, c.unsent = WaterHold(), False  # only while control holds the boiler
        if not c.holding:
            return
        entity = c.options.entity
        assert entity is not None
        if c.circuit.drive is MixingDrive.TARGET:
            limits = target_limits(self._hass, entity)
            maximum, found = c.circuit.maximum, c.target.found
            shown = target_read(self._hass, entity)
            if found is not None and cannot_close(limits, maximum) and self._out_of_reach(entity):
                c.failed = True
                return
            drive, value = hand_back_target(c.target, maximum, limits, shown=shown)
            if value is None or await self._async_write(
                c, entity, value, limits, exact=True, timeout_s=timeout_s
            ):
                c.target, c.command, c.failed = drive, None, False
            return
        valve, position = hand_back_valve(c.valve)
        if position is None or await self._async_write(
            c, entity, position, None, timeout_s=timeout_s
        ):
            c.valve, c.command = valve, None
        else:
            c.valve = unwritten_valve(c.valve, valve)  # W58: X is over all the same

    async def async_hand_back(self, timeout_s: float = WRITE_TIMEOUT_S) -> None:
        """Every drive handed back (control stopping, or an error), each write within
        ``timeout_s`` — at the stop the boiler's own hand-back follows within its budget: never
        raises."""
        for c in self._circuits.values():
            try:
                await self._async_hand_back(c, timeout_s)
            except Exception:  # the boiler's own hand-back must still go out
                count_failed(self._hass, "mixing_valves")
                _LOGGER.exception("Handing a mixing valve back failed")

    def _out_of_reach(self, entity: str) -> bool:
        state = self._hass.states.get(entity)
        return state is None or state.state == "unavailable"

    async def _async_write(
        self,
        c: _Circuit,
        entity: str,
        value: float,
        limits: EntityLimits | None,
        *,
        exact: bool = False,
        timeout_s: float = WRITE_TIMEOUT_S,
    ) -> bool:
        """One write, in the entity's own unit, within ``timeout_s``; whether it went through. A
        failure is logged once until a write gets through again, and shown."""
        domain = _domain(entity)
        service, key = _SERVICES[domain]
        data: float | int = round(value) if domain == "valve" else value
        try:
            if self._out_of_reach(entity):
                raise ValueError(f"{entity} is not there")
            if limits is not None:
                data = self._own(entity, value, limits, exact=exact)
            async with asyncio.timeout(timeout_s):
                await self._hass.services.async_call(
                    domain, service, {"entity_id": entity, key: data}, blocking=True,
                    context=Context(),
                )  # fmt: skip
        except Exception as err:  # a cancellation (no Exception) passes: a stop's own
            if not c.failed:
                _LOGGER.warning("Writing %s to %s failed: %r", data, entity, err)
            c.failed = True
            return False
        c.failed = False
        return True

    def _own(self, entity: str, value: float, limits: EntityLimits, *, exact: bool) -> float:
        """A °C target in the entity's own unit, on its step and never above its highest —
        rounded down where a step up would pass the value (a hand-back's value goes as found)."""
        state = self._hass.states.get(entity)
        assert state is not None  # checked by the caller
        unit = _unit(self._hass, state)
        shown = celsius_to(value, unit, unitless(self._hass))
        if shown is None:
            raise ValueError(f"{entity}: no temperature unit")
        if exact or limits.step is None:
            return round(shown, 2)
        zero, one = (celsius_to(v, unit, unitless(self._hass)) for v in (0.0, 1.0))
        assert zero is not None
        assert one is not None
        step = limits.step * (one - zero)
        low = None if limits.low is None else celsius_to(limits.low, unit, unitless(self._hass))
        base = 0.0 if low is None else low
        n = int((shown - base) / step + 1e-6)
        return round(base + n * step, 6)

    # --- the store -----------------------------------------------------------------------

    def rename_entity(self, old: str, new: str) -> bool:
        """W42: Home Assistant renamed an entity: a drive of it goes on through the new name, its
        hold stored under it. Whether one did."""
        changed = False
        for c in self._circuits.values():
            if c.options.entity == old:
                c.options = replace(c.options, entity=new)
                changed = True
        return changed

    def forget_left(self, entity: str) -> bool:
        """W42: the user confirmed the notice of a valve left held: every stored hold naming
        ``entity`` that no circuit here takes back goes, so no later save brings it back. A drive
        that holds the entity now keeps its own hold. Whether one went."""
        gone = [cid for cid, record in self._untold.items() if record.get("entity") == entity]
        for cid in gone:
            del self._untold[cid]
        return bool(gone)

    def stored(self) -> dict[str, Any]:
        """What a restart must know: each drive that holds its entity, with A's target found —
        never above the circuit's maximum, as it is put back and as the user may be told it — and
        that maximum, by which a notice caps it (W42). With them the holds no circuit here takes
        back, whose notice the user has not confirmed (W42)."""
        found: dict[str, Any] = {}
        for cid, c in self._circuits.items():
            if c.holding:
                before = c.target.found
                found[cid] = {
                    "entity": c.options.entity,
                    "drive": c.circuit.drive.value,
                    "found": None if before is None else min(before, c.circuit.maximum),
                    "maximum": c.circuit.maximum,
                    "written": c.command,
                }
        driven = {record["entity"] for record in found.values()}
        for cid, record in self._untold.items():
            if record["entity"] in driven:
                continue  # held again: nobody has to put it right by hand
            key = cid
            while key in found:  # its circuit holds another entity now
                key += "_"
            found[key] = record
        return found

    def restore(self, raw: object) -> None:
        """What the last run stored: a drive held through the same entity and drive is held again
        — handed back at the first step control does not hold the boiler; another's is left: the
        setup has told the user of it (``split_stored``), or could not, and it stays stored until
        its notice is confirmed (``forget_left``)."""
        self._untold = {}
        if not isinstance(raw, Mapping):
            return
        for cid, kept in raw.items():
            if not isinstance(kept, Mapping):
                continue
            c, entity = self._circuits.get(str(cid)), kept.get("entity")
            if c is None or entity != c.options.entity or kept.get("drive") != c.circuit.drive:
                if isinstance(entity, str) and entity:
                    self._untold[str(cid)] = dict(kept)
                continue
            written = parse_number(kept.get("written"))
            if c.circuit.drive is MixingDrive.TARGET:
                found = parse_number(kept.get("found"))
                c.target = TargetDrive(True, found, written, None)
            else:
                kept_at = (
                    VALVE_CLOSED if written is None else max(VALVE_CLOSED, min(VALVE_OPEN, written))
                )
                c.valve = replace(ValveDrive(), holding=True, output=kept_at, position=written)
            c.command = written
