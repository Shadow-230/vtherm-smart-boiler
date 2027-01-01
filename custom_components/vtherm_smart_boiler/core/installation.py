"""The installation: one boiler, its circuits and the rooms on each circuit.

The rooms are VT's (I12.11, the user's decision of 2026-11-25): the thermostats VT hands to the
plugin and counts for its central boiler, known only at run time. What the options keep is the
mapping of rooms to circuits: with one circuit every room is its, and only which rooms have
underfloor heating or convectors is stored; with several, each circuit lists the rooms it feeds.
``Installation.with_rooms`` puts the two together for the rooms VT hands over now.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # ``core.water`` reads the curve, which reads this module
    from .water import WaterChoice


class BoilerClass(StrEnum):
    """What the plugin can do with the boiler, from what its integration can write."""

    FLOW_SETPOINT = "flow_setpoint"
    CURVE_ONLY = "curve_only"
    ON_OFF = "on_off"
    READ_ONLY = "read_only"


class DhwType(StrEnum):
    NONE = "none"
    STORAGE = "storage"
    COMBI = "combi"


class BoilerType(StrEnum):
    """The boiler's type by its standard name (I6, decision 8). The analysis reads its hot water
    as ``DhwType``: a combi with a built-in tank reheats now and then, as a tank does."""

    SINGLE = "single"  # single-function: heating only, no hot water
    SINGLE_TANK = "single_tank"  # single-function with a hot-water tank
    COMBI = "combi"  # combi: instantaneous hot water
    COMBI_TANK = "combi_tank"  # combi with a built-in tank

    @property
    def dhw(self) -> DhwType:
        return {
            BoilerType.SINGLE: DhwType.NONE,
            BoilerType.SINGLE_TANK: DhwType.STORAGE,
            BoilerType.COMBI: DhwType.COMBI,
            BoilerType.COMBI_TANK: DhwType.STORAGE,
        }[self]

    @property
    def heats_hot_water(self) -> bool:
        return self.dhw is not DhwType.NONE

    @classmethod
    def suggested_for(cls, dhw: object) -> BoilerType | None:
        """The type an entry made before it most likely has, from its stored hot-water kind: a
        tank on a single-function boiler, the commoner one; none for a value it cannot read."""
        return {
            DhwType.NONE.value: cls.SINGLE,
            DhwType.STORAGE.value: cls.SINGLE_TANK,
            DhwType.COMBI.value: cls.COMBI,
        }.get(dhw if isinstance(dhw, str) else "")


class BoilerTechnology(StrEnum):
    """How the boiler burns, by EU Directive 92/42/EEC's types (the owner's decision of
    2026-11-30): it sets the lowest water temperature's default (``core.limits``). Asked for a
    boiler that burns fuel; a boiler that condenses is condensing, the other two do not."""

    CONDENSING = "condensing"
    # Runs continuously at a supply of 35–40 °C, possibly condensing at times (Art. 2).
    LOW_TEMPERATURE = "low_temperature"
    STANDARD = "standard"  # needs a higher supply: its manual's minimum


class HeatSource(StrEnum):
    """What the boiler burns or uses (I6, decision 7): it decides which fields, signals and
    alarms apply. "Other", like an entry without an answer, keeps them all."""

    GAS = "gas"  # natural gas; an entry made before LPG was its own answer may be LPG too
    LPG = "lpg"  # liquefied petroleum gas (propane): its flue gas condenses lower
    OIL = "oil"
    ELECTRIC = "electric"
    OTHER = "other"

    @property
    def burns_fuel(self) -> bool:
        """A burner — a flame, flue gas, maybe condensing — rather than heating elements."""
        return self is not HeatSource.ELECTRIC


class CircuitControl(StrEnum):
    """Who sets a circuit's water temperature."""

    UNMIXED_SHARED = "unmixed_shared"  # one loop straight from the boiler
    THROUGH_BOILER = "through_boiler"  # e.g. OpenTherm CH2 or the boiler's mixing module
    SEPARATE = "separate"  # an external mixing controller
    PASSIVE_FIXED = "passive_fixed"  # a thermostatic mixing valve at a fixed temperature
    # I28 (the owner's decisions of 2026-12-09): a mixing valve the plugin runs — it works out
    # the circuit's water (a fixed temperature or a curve of its own) and drives the valve,
    # through a controller that takes a target or a valve that takes a position.
    MIXING_VALVE = "mixing_valve"


class MixingTarget(StrEnum):
    """I28.1: what a mixing circuit's water follows — one temperature, or a curve of its own."""

    FIXED = "fixed"
    CURVE = "curve"


class MixingDrive(StrEnum):
    """I28.1, the owner's answer 1: how the plugin drives a mixing valve — **A** a controller
    that takes a target temperature (``number``, ``input_number`` or a ``climate``'s temperature),
    **B** a valve that takes a position, 0–100 % (``number`` or ``valve``). C, a three-point
    actuator on two switches, is not in 0.2.3."""

    TARGET = "target"
    POSITION = "position"


class SecondDevice(StrEnum):
    """W32 (R6.3): what sets the water of a circuit the boiler mixes itself — ESPHome, whose boiler
    takes that circuit's water as a value of its own and mixes it, or EMS-ESP, which sets the
    boiler's mixing module: there the boiler's water is the plugin's to ask for, with an excess."""

    ESPHOME = "esphome"
    EMS_ESP = "ems_esp"


class EmitterType(StrEnum):
    RADIATOR = "radiator"
    UNDERFLOOR = "underfloor"
    CONVECTOR = "convector"


@dataclass(frozen=True, slots=True)
class Boiler:
    boiler_class: BoilerClass
    dhw: DhwType = DhwType.NONE
    condensing: bool = True
    bypass: bool = False  # the heating water always has a path: a bypass valve or low-loss header
    # W64: "Gives no heat" tells the boiler's own pauses too, its pump standing: the user's choice.
    count_pauses: bool = False


@dataclass(frozen=True, slots=True)
class Circuit:
    """A heating circuit.

    ``fixed_temperature`` is the declared water temperature of a passive fixed circuit.
    ``max_flow`` caps the setpoint this circuit may receive (e.g. underfloor); the boiler may
    overshoot it by its own hysteresis, so an information alarm rises once the measured flow
    has stayed above ``max_flow_alarm`` for ``max_flow_alarm_s`` (decision 10).
    """

    circuit_id: str
    control: CircuitControl = CircuitControl.UNMIXED_SHARED
    fixed_temperature: float | None = None
    max_flow: float | None = None
    max_flow_alarm: float | None = None  # °C; only with a maximum
    max_flow_alarm_s: float | None = None  # seconds above it before the alarm rises
    # I8 (decision F3): a circuit run by other automation — the water it needs while it asks,
    # entered (an entity's reading comes first; the control options hold which).
    needed: float | None = None
    # I14.1: whether a circuit fed straight from the boiler feeds underfloor loops without their
    # own mixer, as the user answered; ``None``: not answered, or "I don't know". W32: asked of one
    # run by other automation without a mixer, and of one the boiler mixes itself, too.
    unmixed_underfloor: bool | None = None
    # I14.8 (N28): the VT thermostats on this circuit that VT's central boiler leaves out on
    # purpose, by the user's choice — a radiator left open as a bypass, say: no rooms, they get
    # the circuit's water and never ask for heat.
    outside_zones: frozenset[str] = frozenset()
    # I28.1: a mixing valve the plugin runs (``CircuitControl.MIXING_VALVE``) — what its water
    # follows, the fixed temperature, its own curve's slope and shift, and how the valve is
    # driven; ``None`` for any other circuit, or where not given (control is then blocked).
    mixing_target: MixingTarget | None = None
    mixing_temperature: float | None = None
    mixing_slope: float | None = None
    mixing_shift: float | None = None
    mixing_drive: MixingDrive | None = None
    # I28.1 (EN 1264-4 §4.2.2.5.1): the user confirmed the floor's own safety limiter is fitted —
    # a floor behind a mixing valve the plugin runs needs it, or control is blocked.
    floor_limiter: bool = False
    # W32: how much warmer the boiler's water must be than the water after the circuit's mixer, K;
    # ``None``: not given — its kind's first value holds — or its kind has none
    # (``core.mixing.EXCESS_FIRST_K``, ``core.mixing.excess_of``).
    water_excess: float | None = None
    # W32: the circuit's water as the user chose it, for every kind but a mixing valve the plugin
    # runs — the main curve's, a curve of its own (slope and shift) or one temperature. ``None``:
    # never answered; a slope or a temperature that merely stands then switches nothing on.
    water_choice: WaterChoice | None = None
    water_slope: float | None = None
    water_shift: float | None = None
    water_temperature: float | None = None
    # W32: the same for the rooms marked underfloor on a circuit fed straight from the boiler,
    # where they share it with other rooms.
    floor_choice: WaterChoice | None = None
    floor_slope: float | None = None
    floor_shift: float | None = None
    floor_temperature: float | None = None
    # W32: whether a circuit run by other automation has a mixer; ``None``: never answered — it
    # works as before the question.
    has_mixer: bool | None = None
    # W32 (R6.3): a circuit the boiler mixes itself (``CircuitControl.THROUGH_BOILER``) — the
    # entity that takes its water and the one that switches it (ESPHome: the circuit's enable;
    # EMS-ESP: the module's pump); on ESPHome also the two that say whether the boiler has it and
    # whether it runs, and one that reads its water back, where the number does not.
    second_setpoint: str | None = None
    second_switch: str | None = None
    second_present: str | None = None
    second_active: str | None = None
    second_read_back: str | None = None
    # EMS-ESP: whether a control unit of the boiler runs the circuit; ``None``: never answered.
    boiler_controls: bool | None = None
    # EMS-ESP: whether the module's pump command carries the water it reported last (an MM10, or
    # one not known): its pump is then never switched on before it reports the plugin's water.
    second_pump_with_setpoint: bool = True
    # W61 (R8): a circuit run by other automation that asks by its entity has its own way for the
    # water: its request passes the guard of open valves. Off unless the user ticks it.
    own_way: bool = False

    @property
    def unmixed(self) -> bool:
        """Whether its emitters get the boiler's water as it is: fed straight from the boiler, or
        run by other automation without a mixer, as the user answered (W32) — with its water:
        answered by half, it works as before the questions."""
        return self.control is CircuitControl.UNMIXED_SHARED or (
            self.control is CircuitControl.SEPARATE
            and self.has_mixer is False
            and self.water_choice is not None
        )


@dataclass(frozen=True, slots=True)
class Zone:
    """A room — a VT thermostat — on a circuit. ``devices``: the room's own devices this circuit
    feeds, where it feeds only some — a room in two circuits is listed in each by its devices
    (I8.8b, decision F2); empty: the whole room."""

    zone_id: str
    circuit_id: str
    emitter: EmitterType = EmitterType.RADIATOR
    devices: frozenset[str] = frozenset()


class IssueCode(StrEnum):
    NO_CIRCUIT = "no_circuit"
    DUPLICATE_CIRCUIT = "duplicate_circuit"
    DUPLICATE_ZONE = "duplicate_zone"
    DUPLICATE_DEVICE = "duplicate_device"
    UNKNOWN_CIRCUIT = "unknown_circuit"
    FIXED_TEMPERATURE_MISSING = "fixed_temperature_missing"
    EMPTY_CIRCUIT = "empty_circuit"
    UNDERFLOOR_WITHOUT_MAX_FLOW = "underfloor_without_max_flow"
    UNDERFLOOR_NOT_ANSWERED = "underfloor_not_answered"


class Severity(StrEnum):
    ERROR = "error"  # the configuration cannot be used
    WARNING = "warning"  # usable, but the user should know


@dataclass(frozen=True, slots=True)
class Issue:
    code: IssueCode
    severity: Severity
    subject: str | None = None  # the circuit or zone concerned


@dataclass(frozen=True, slots=True)
class Installation:
    """``zones``: as the options map the rooms (``with_rooms``), or — resolved — the rooms VT
    hands over now on their circuits."""

    boiler: Boiler
    circuits: tuple[Circuit, ...]
    zones: tuple[Zone, ...] = ()

    @property
    def every_room(self) -> bool:
        """One circuit: every room is its (I12.11); its zones list only the rooms' emitters."""
        return len(self.circuits) == 1

    def with_rooms(self, rooms: Sequence[str]) -> Installation:
        """The installation with the rooms VT hands over now (I12.11): with one circuit each room
        on it, its emitter as listed — a radiator where none is; with several, the rooms each
        circuit lists that are rooms now. A room no circuit lists is on none."""
        if self.every_room:
            only = self.circuits[0].circuit_id
            emitters = {z.zone_id: z.emitter for z in self.zones}
            zones = tuple(
                Zone(room, only, emitters.get(room, EmitterType.RADIATOR))
                for room in dict.fromkeys(rooms)
            )
        else:
            present = set(rooms)
            zones = tuple(z for z in self.zones if z.zone_id in present)
        return replace(self, zones=zones)

    def circuit(self, circuit_id: str) -> Circuit | None:
        return next((c for c in self.circuits if c.circuit_id == circuit_id), None)

    def zone(self, zone_id: str) -> Zone | None:
        return next((z for z in self.zones if z.zone_id == zone_id), None)

    @property
    def zone_ids(self) -> tuple[str, ...]:
        """Each zone once, in the order listed — a zone split between circuits is one zone."""
        return tuple(dict.fromkeys(z.zone_id for z in self.zones))

    @property
    def outside_zones(self) -> frozenset[str]:
        """I14.8: the VT thermostats outside the boiler on purpose, of every circuit."""
        return frozenset(zone for c in self.circuits for zone in c.outside_zones)

    def zones_in(self, circuit_id: str) -> tuple[Zone, ...]:
        return tuple(z for z in self.zones if z.circuit_id == circuit_id)

    def emitters_in(self, circuit_id: str) -> frozenset[EmitterType]:
        return frozenset(z.emitter for z in self.zones_in(circuit_id))

    def unmixed_underfloor(self, circuit: Circuit) -> bool | None:
        """I14.1: whether a circuit that gets the boiler's water as it is feeds underfloor loops
        without their own mixer — yes where the user said so or a room on it is marked underfloor
        (the more cautious reading wins), no where the user said no, ``None`` where not answered.
        W32: one of other automation without a mixer is asked too, as its floor may have no room
        in VT, and so is one the boiler mixes itself: the plugin sets the water of that floor. Any
        other circuit: no — a valve or other automation sets its water."""
        if not circuit.unmixed and circuit.control is not CircuitControl.THROUGH_BOILER:
            return False
        if circuit.unmixed_underfloor or EmitterType.UNDERFLOOR in self.emitters_in(
            circuit.circuit_id
        ):
            return True
        return circuit.unmixed_underfloor

    def floor_rooms(self, circuit: Circuit) -> frozenset[str]:
        """W32: the rooms marked underfloor on a circuit fed straight from the boiler which they
        share with other rooms — those that may have water of their own there; none on any other
        circuit, or where every room of it has underfloor heating: the circuit's own water is
        theirs. With one circuit, the rooms without underfloor heating are known only at run time
        (``with_rooms``): those marked are taken to share it."""
        if circuit.control is not CircuitControl.UNMIXED_SHARED:
            return frozenset()
        rooms = self.zones_in(circuit.circuit_id)
        floor = frozenset(z.zone_id for z in rooms if z.emitter is EmitterType.UNDERFLOOR)
        shared = self.every_room or len(floor) < len(rooms)
        return floor if shared else frozenset()

    def issues(self) -> list[Issue]:
        """Problems with the configuration; any ``ERROR`` makes it unusable."""
        found: list[Issue] = []
        if not self.circuits:
            found.append(Issue(IssueCode.NO_CIRCUIT, Severity.ERROR))
        circuit_counts = Counter(c.circuit_id for c in self.circuits)
        found.extend(
            Issue(IssueCode.DUPLICATE_CIRCUIT, Severity.ERROR, cid)
            for cid, count in circuit_counts.items()
            if count > 1
        )
        found.extend(
            Issue(IssueCode.DUPLICATE_ZONE, Severity.ERROR, zid) for zid in self._listed_twice()
        )
        device_counts = Counter(d for z in self.zones for d in z.devices)
        found.extend(
            Issue(IssueCode.DUPLICATE_DEVICE, Severity.ERROR, device)
            for device, count in device_counts.items()
            if count > 1
        )
        found.extend(
            Issue(IssueCode.UNKNOWN_CIRCUIT, Severity.ERROR, z.zone_id)
            for z in self.zones
            if z.circuit_id not in circuit_counts
        )
        for circuit in self.circuits:
            cid = circuit.circuit_id
            if (
                circuit.control is CircuitControl.PASSIVE_FIXED
                and circuit.fixed_temperature is None
            ):
                found.append(Issue(IssueCode.FIXED_TEMPERATURE_MISSING, Severity.ERROR, cid))
            emitters = self.emitters_in(cid)
            if not emitters and not self.every_room:  # one circuit takes every room (I12.11)
                found.append(Issue(IssueCode.EMPTY_CIRCUIT, Severity.WARNING, cid))
            if circuit.control is CircuitControl.THROUGH_BOILER:
                continue  # asked only where the plugin sets it: control's own blockers say so (W32)
            underfloor = self.unmixed_underfloor(circuit)
            if underfloor is None:
                found.append(Issue(IssueCode.UNDERFLOOR_NOT_ANSWERED, Severity.WARNING, cid))
            elif underfloor and circuit.max_flow is None:
                found.append(Issue(IssueCode.UNDERFLOOR_WITHOUT_MAX_FLOW, Severity.WARNING, cid))
        return found

    def _listed_twice(self) -> list[str]:
        """Zones listed more than once where a zone may not be: whole in any of its listings,
        or twice in one circuit (I8.8b: a zone split by its devices is listed once in each)."""
        listings: dict[str, list[Zone]] = {}
        for zone in self.zones:
            listings.setdefault(zone.zone_id, []).append(zone)
        return [
            zone_id
            for zone_id, listed in listings.items()
            if len(listed) > 1
            and (
                any(not z.devices for z in listed)
                or len({z.circuit_id for z in listed}) < len(listed)
            )
        ]

    @property
    def is_valid(self) -> bool:
        return not any(issue.severity is Severity.ERROR for issue in self.issues())
