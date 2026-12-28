"""The simulated installation behind the test component; no Home Assistant imports.

It wraps the plant (``plant``) with what a real installation adds around it:

- how writes reach the boiler: an OpenTherm-Gateway-like command path (``CS``, ``CH``, ``MM``,
  ``HW`` and transparent commands, a gateway reset), whose read-back shows what
  ``opentherm_gw`` shows — the gateway's acknowledgement at once, then what the boiler gets at
  the next exchange: a boiler that refuses ID 1 drops the override there (the PIC clears it
  without a message), so it reads "confirmed, then dropped" (Open after R6 #2); a writable
  setpoint of a given write type with an external-control switch; a heating switch with a write
  type of its own, which never renews the setpoint's override (an EMS-ESP-like device); the
  writable setpoint's device as one of the plugin's device files describes it (``device``, T9):
  a setpoint that lapses at the file's time, one held until the device restarts and then back at
  its initial value, and "off" as the file's setpoint, which stops heating while repeated; a relay
  on an on/off boiler's room-thermostat terminals (``relay``);
- zone valves: thermostatic heads, switches driven from outside (VT's thermostats in the test
  Home Assistant), or switches driven by a TPI stand-in for VT (``tpi``, P-114); a zone VT
  switched off closes its valve, one in VT's "sleep" holds it open (S-05);
- a wall thermostat on the gateway, with its own setting and program (``thermostat``);
- hot water runs, faults the boiler reports as stopping it, and faults for scenarios — a failed
  signal, another controller writing, a boiler ignoring writes;
- optionally a hot-water tank the boiler charges by its own setpoint and switch-on difference
  (``tank``), whose setpoint a writable entity changes and the gateway keeps;
- the boiler's own ignition counts, OpenTherm IDs 113 (unsuccessful burner starts) and 114 (flame
  signal too low), raised by a scenario and reset as a service technician resets them; the
  gateway shows them 0 after its reset until its poll reads them again;
- the gateway's own count of its restarts (W29), as the OTGW firmware's reboot count: one higher
  once the gateway is back from a reset, out of reach with it until then;
- optionally a circuit behind a mixing valve (``mixing``, I28.6), its valve driven by a position
  written from outside (drive B) or by a built-in controller that takes a target (drive A), with
  its faults: the valve stuck, the controller's target ignored;
- optionally (L74) circuits with water of their own (``circuits``), replaced in place and put back
  (``set_circuits``); among them the second circuit the boiler, or its mixer module, mixes itself,
  its setpoint and switch written from outside (``second_writes``), with its faults
  (``set_second``);
- the boiler's own lowest water (``set_lowest_water``). A device that shows the boiler's own
  setpoint reads the raised value back, unless a scenario says not (``setpoint_shown``); an
  OpenTherm Gateway goes on showing what it sends, as a real one does.

It records every command it receives; only writes of type persistent count as persistent, and
heating on/off writes have their own counter (P-113); the mixing valve's and the second circuit's
writes are kept apart (``mixing_writes``, ``second_writes``). What a boiler and its gateway keep
through a restart — the tank's setpoint, the ignition counts and the gateway's restarts, and the
mixing valve's command or its controller's target — is in ``memory``; circuits fitted by
``set_circuits`` are not.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Any

from .circuits import BoilerMixedCircuit, BoilerMixedSetup, SecondKind, Setup
from .mixing import MixingCircuit, MixingDrive, MixingSetup
from .plant import HOUR, Plant, PlantOutput, Request, WithoutOverride, boiler_setpoint
from .profiles import (
    BOILERS,
    HOUSES,
    ZoneProfile,
    light_bedroom_zones,
    radiator_zones,
    shared_loop_zones,
    underfloor_zones,
)
from .relay import RelayModel, StartUp
from .tank import Tank, TankSetup
from .thermostat import WallKind, WallThermostat
from .tpi import TpiConfig, TpiZone

GATEWAY_MIN_EXPIRING = 8.0  # an OTGW control setpoint below this (and above 0) never lapses
GATEWAY_RESET_S = 10.0  # a gateway restarting is out of reach this long (test-only)
# After a reset the gateway shows the water pressure as 0.0 until its own poll reads it again
# (L3: a PIC reset zeroes its stored values). The poll's interval is assumed (test-only).
GATEWAY_PRESSURE_POLL_S = 60.0
MAX_STEP_S = 10.0
# A clock that jumps further than this (a test's frozen clock released at its end, a host waking
# up) is not stepped through in full: only its last ``MAX_CATCH_UP_S`` is simulated.
MAX_CATCH_UP_S = 6 * HOUR
ZONE_LAYOUTS: dict[str, Callable[[], tuple[ZoneProfile, ...]]] = {
    "radiators": radiator_zones,
    "radiators_light_bedroom": light_bedroom_zones,  # the gateway's configuration (L15)
    "underfloor": underfloor_zones,
    "shared_loop": shared_loop_zones,
}
FAULTS = ("low_pressure_fault", "boiler_lockout")  # each stops the boiler while it holds
# PB-93: the boiler's signals an OpenTherm Gateway carries (its boiler and thermostat devices);
# the failed signal "gateway_all" takes them with the gateway, as a lost gateway link does. The
# weather, the pump and the relay are not read through it.
GATEWAY_CARRIED = frozenset(
    {
        "flame",
        "flow",
        "return",
        "modulation",
        "ch_setpoint",
        "dhw_active",
        "pressure",
        "outdoor",
        "ch_active",
        "thermostat_setpoint",
        *FAULTS,
        "fault_indication",
    }
)
# The boiler's ignition counts (OpenTherm IDs 113 and 114): unsigned 16-bit, wrapping past this.
COUNTER_WRAP = 65536
COUNTERS = ("failed_ignitions", "flame_losses")


class Topology(StrEnum):
    WITH_THERMOSTAT = "with_thermostat"  # without an override the boiler follows its own curve
    STANDALONE = "standalone"  # without an override the boiler does not heat


class WriteType(StrEnum):
    EXPIRING = "expiring"
    PERSISTENT = "persistent"
    HELD = "held"


class Valves(StrEnum):
    THERMOSTATIC = "thermostatic"  # heads at each zone's target
    SWITCH = "switch"  # a switch per zone, e.g. VT's underlying heater
    TPI = "tpi"  # a switch per zone driven by a TPI stand-in for VT


class ZoneMode(StrEnum):
    """A zone as VT has it: heating, off — its valve closed (S-05) — or VT's "sleep", which shows
    off with its valve held open."""

    HEAT = "heat"
    OFF = "off"
    SLEEP = "sleep"


@dataclass(frozen=True, slots=True)
class RelaySetup:
    """The relay's own settings in the model (``relay.RelayModel``)."""

    start_up: StartUp = StartUp.OFF
    off_timer_s: float | None = None
    timer_restarts_on_repeat: bool = True
    assumed_state: bool = False


@dataclass(frozen=True, slots=True)
class DeviceBehaviour:
    """What the writable setpoint's device does with a write, as one of the plugin's device files
    says (``device.read_device``; T9 of the device templates' plan)."""

    device: str  # the file's id
    write_type: WriteType  # the setpoint's: expiring (EMS-ESP) or held (ESPHome)
    expires_after_s: float | None = None  # an expiring setpoint lapses this long after a write
    ch_write_type: WriteType | None = None  # the heating switch's, where the file gives one
    # "Off" written as this setpoint (the file's ``off_method: setpoint``): heating stops while it
    # is in force, and it lapses as any setpoint of its write type.
    off_setpoint: float | None = None


@dataclass(frozen=True, slots=True)
class SimConfig:
    boiler: str = "condensing_small"
    house: str = "average"
    zones: str = "radiators"
    valves: Valves = Valves.THERMOSTATIC
    topology: Topology = Topology.WITH_THERMOSTAT
    write_type: WriteType = WriteType.EXPIRING
    # The heating switch's own write type: a device keeps it (ESPHome's switch, EMS-ESP's
    # "heating off") — Open after R6 #2.
    ch_write_type: WriteType = WriteType.HELD
    outdoor: float = 3.0
    override_expires_s: float = 60.0
    hand_back_value: float = 0.0  # a write of this value to the setpoint entity hands back
    wall_thermostat: WallKind | None = None  # a wall thermostat on the gateway's terminals
    relay: RelaySetup | None = None  # an on/off boiler switched by a relay
    restart_lockout_s: float | None = None  # the boiler profile's own, unless given
    tpi: TpiConfig = field(default_factory=TpiConfig)
    tank: TankSetup | None = None  # a hot-water tank the boiler charges (``tank``)
    # T9: the writable setpoint's device as a device file describes it; its write types and lapse
    # replace the ones above (``with_device``). None: those above, as before.
    device: DeviceBehaviour | None = None
    # What a restarted device starts from, as a write of its own; None: nothing — unknown, as an
    # ESPHome number with neither an initial value nor a restored one.
    initial_setpoint: float | None = None
    # I28.6: some rooms on a circuit behind a mixing valve; None: none, as before.
    mixing: MixingSetup | None = None
    circuits: tuple[Setup, ...] = ()  # L74: circuits with water of their own (``circuits.py``)
    # L74: the installation has the entities of a circuit the boiler mixes itself; without them
    # no such circuit is taken.
    second_circuit: bool = False
    lowest_water: float | None = None  # the boiler's own lowest heating water, °C


def with_device(config: SimConfig) -> SimConfig:
    """The configuration with its device file's behaviour in force (T9): the setpoint's write type
    and its lapse, and the heating switch's write type where the file gives one."""
    device = config.device
    if device is None:
        return config
    ch_write_type = config.ch_write_type if device.ch_write_type is None else device.ch_write_type
    lapse = config.override_expires_s if device.expires_after_s is None else device.expires_after_s
    return replace(
        config,
        write_type=device.write_type,
        ch_write_type=ch_write_type,
        override_expires_s=lapse,
    )


@dataclass
class Commands:
    """Every command the boiler received, by path, with its time."""

    gateway: list[tuple[float, str, object]] = field(default_factory=list)
    entity: list[tuple[float, str, object]] = field(default_factory=list)
    persistent_writes: int = 0  # writes of type persistent only (P-113)
    ch_writes: int = 0  # heating on/off writes, through the gateway or an entity (P-113)
    dhw_enable_writes: int = 0


class Simulation:
    def __init__(self, config: SimConfig, now: float) -> None:
        self.configured = config  # as given; ``set_device`` starts from it again
        config = with_device(config)
        self.config = config
        self.topology = config.topology  # switched by ``set_topology`` (PB-89)
        self.zones = ZONE_LAYOUTS[config.zones]()
        self._index = {z.zone_id: i for i, z in enumerate(self.zones)}
        boiler = BOILERS[config.boiler]
        if config.restart_lockout_s is not None:
            boiler = replace(boiler, anti_cycle_s=config.restart_lockout_s)
        if config.lowest_water is not None:
            boiler = replace(boiler, lowest_water=config.lowest_water)
        self._check_second(config.circuits)
        without = (
            WithoutOverride.OFF
            if config.topology is Topology.STANDALONE
            else WithoutOverride.OWN_CURVE
        )
        self.plant = Plant(
            boiler,
            HOUSES[config.house],
            self.zones,
            water=35.0,
            override_expires_s=config.override_expires_s,
            without_override=without,
            mixing=config.mixing,
            circuits=config.circuits,
        )
        self.plant.settle(config.outdoor)
        self.outdoor = config.outdoor
        self.valves = {z.zone_id: False for z in self.zones}
        self.modes = {z.zone_id: ZoneMode.HEAT for z in self.zones}
        self.tpi = {z.zone_id: TpiZone(config.tpi) for z in self.zones}
        self.failed: set[str] = set()
        # I12.31: rooms whose thermometer shows a frozen value — available, no longer updated.
        self.frozen_rooms: dict[str, float] = {}
        self.forced: float | None = None  # another controller keeps writing this setpoint
        self.ignore_writes = False  # every write dropped before the boiler, unacknowledged
        self.refuses_id1 = False  # the boiler answers ID 1 with Data-Invalid: the PIC drops CS
        # No setpoint above this, shown in the acknowledgement (a device's own limit); a limit in
        # the boiler behind a gateway is ``plant.boiler_clip`` (PB-91).
        self.clip: float | None = None
        self.device_away_until: float | None = None  # a held device restarting (entity path)
        self.device_restarts = 0  # each loses what the device was given
        self.external_control = True  # the switch that lets writes through
        self.dhw_until: float | None = None
        self.dhw_enable = True
        self.faults: set[str] = set()
        self.gateway_ack: float | None = None  # the gateway's acknowledgement, until the exchange
        self.gateway_away_until: float | None = None  # a gateway reset in progress
        self.gateway_pressure_from: float | None = None  # 0.0 bar shown before this, after a reset
        self.gateway_restarts = 0  # W29: the gateway's own count, one higher once it is back
        self.gateway_fault_flags: set[str] = set()  # the fault flags the gateway last read
        relay = config.relay
        self.relay = (
            None
            if relay is None
            else RelayModel(
                start_up=relay.start_up,
                off_timer_s=relay.off_timer_s,
                timer_restarts_on_repeat=relay.timer_restarts_on_repeat,
                assumed_state=relay.assumed_state,
            )
        )
        wall = config.wall_thermostat
        self.wall = None if wall is None else WallThermostat(wall)
        self.tank = None if config.tank is None else Tank(config.tank)
        self.counters = dict.fromkeys(COUNTERS, 0)  # the boiler's ignition counts (IDs 113, 114)
        self.commands = Commands()
        # The mixing valve's writes (its position, or its controller's target), with their time.
        self.mixing_writes: list[tuple[float, str, float]] = []
        # What the controller's target entity shows while its target is ignored: what was written
        # (False), or the target the controller keeps, the write undone (True).
        self.mixing_read_back = False
        # The second circuit's writes ("setpoint", or "heating": its switch), with their time.
        self.second_writes: list[tuple[float, str, float | bool]] = []
        # The boiler's setpoint reads back raised to its own lowest water, or as it was asked.
        self.lowest_water_shown = True
        self.t = now
        self._device_started(now)  # the device starts with the installation
        self.last: PlantOutput = self._run(0.0)

    # --- time -----------------------------------------------------------------------------

    def advance(self, now: float) -> PlantOutput:
        """Step the plant up to ``now`` in steps of at most ``MAX_STEP_S``; without time passing,
        a step of zero length takes in a command at once, as a gateway reports it back. A jump
        beyond ``MAX_CATCH_UP_S`` is simulated for its last ``MAX_CATCH_UP_S`` only."""
        if now - self.t <= 1e-9:
            self._step(0.0)
        if now - self.t > MAX_CATCH_UP_S:
            self.t = now - MAX_CATCH_UP_S
        while now - self.t > 1e-9:
            dt = min(MAX_STEP_S, now - self.t)
            self.t += dt
            self._step(dt)
        return self.last

    def _step(self, dt: float) -> None:
        if dt > 0:
            self._exchange()
        self.last = self._run(dt)

    def _exchange(self) -> None:
        """The next OpenTherm exchange: what the boiler gets replaces the gateway's
        acknowledgement; a boiler that refuses ID 1 makes the gateway drop its override (the PIC
        "zaps" it, with no message)."""
        if self.refuses_id1 and self.plant.override_active(self.t):
            self.plant.clear_override()
        self.gateway_ack = None

    def _run(self, dt: float) -> PlantOutput:
        t = self.t
        if self.gateway_away_until is not None and t >= self.gateway_away_until:
            self.gateway_away_until = None
            self.gateway_restarts += 1
        if self.device_away_until is not None and t >= self.device_away_until:
            self.device_away_until = None
            self._device_started(t)
        if self.forced is not None:
            self.plant.set_setpoint(t, self.forced)
        if self.relay is not None:
            self.relay.advance(t)
        self.plant.fault = bool(self.faults)
        dhw = self.dhw_until is not None and t < self.dhw_until
        tank = self.tank
        # The tank's charge is a hot-water run the boiler starts itself, with hot water enabled.
        charging = tank is not None and tank.regulate(self.dhw_enable)
        openings = self._openings(t)
        out = self.plant.step(t, dt, self.outdoor, dhw or charging, openings, self._request(t))
        if tank is not None:
            tank.advance(t, dt, out.power_kw if out.dhw and charging else 0.0)
        return out

    def _openings(self, t: float) -> list[float]:
        plant = self.plant
        valves = self.config.valves
        if valves is Valves.THERMOSTATIC:
            base = plant.thermostatic_openings()
        elif valves is Valves.SWITCH:
            base = [1.0 if self.valves[z.zone_id] else 0.0 for z in self.zones]
        else:
            base = [
                self.tpi[z.zone_id].advance(t, plant.targets[i], plant.room[i], self.outdoor)
                if self.modes[z.zone_id] is ZoneMode.HEAT
                else 0.0
                for i, z in enumerate(self.zones)
            ]
        modes = [self.modes[z.zone_id] for z in self.zones]
        return [
            0.0 if mode is ZoneMode.OFF else 1.0 if mode is ZoneMode.SLEEP else opening
            for opening, mode in zip(base, modes, strict=True)
        ]

    def _request(self, t: float) -> Request | None:
        """What asks the boiler for heat without an override: the relay's contact, or the wall
        thermostat; ``None``: the boiler's own regulation."""
        if self.relay is not None:
            return Request(self.relay.contact, None, masked=False)
        if self.wall is not None:
            plant = self.plant
            self.wall.update(t, plant.room[self.wall.zone])
            curve = boiler_setpoint(plant.boiler, self.outdoor)
            return self.wall.request(curve, plant.boiler.max_setpoint)
        return None

    # --- what a device that shows the boiler's own setpoint reads back ----------------------

    def setpoint_shown(self) -> float:
        """The first circuit's setpoint as the boiler shows it: raised to its own lowest water,
        unless a scenario says not (``lowest_water_shown``) or it was asked for none (0). What a
        second circuit needs is never in it."""
        asked, lowest = self.last.asked, self.plant.boiler.lowest_water
        if lowest is None or not self.lowest_water_shown or asked <= 0:
            return asked
        return max(asked, lowest)

    # --- what the gateway shows (``opentherm_gw``'s boiler device) -------------------------

    def gateway_reachable(self) -> bool:
        return not {"gateway", "gateway_all"} & self.failed and self.gateway_away_until is None

    def signal_failed(self, key: str) -> bool:
        """A signal failed by a scenario, or carried by a gateway whose whole link is lost."""
        return key in self.failed or ("gateway_all" in self.failed and key in GATEWAY_CARRIED)

    def gateway_read_back(self) -> float | None:
        """The boiler's "Control setpoint 1" as ``opentherm_gw`` shows it: the acknowledgement of
        a command at once, then what the gateway sends the boiler — the override while it holds,
        else what passes from the thermostat side. ``None``: the gateway is out of reach."""
        if not self.gateway_reachable():
            return None
        if self.gateway_ack is not None:
            return self.gateway_ack
        plant = self.plant
        if plant.override_active(self.t) and plant.override_setpoint is not None:
            return plant.override_setpoint
        return self.passed_setpoint()

    def passed_setpoint(self) -> float:
        """ID 1 with no override: the wall thermostat's request, a stand-alone gateway's zero, or
        — without a wall thermostat modelled — the boiler's own curve."""
        if self.relay is None and self.wall is not None:
            curve = boiler_setpoint(self.plant.boiler, self.outdoor)
            request = self.wall.request(curve, self.plant.boiler.max_setpoint)
            return request.setpoint if request.setpoint is not None else curve
        if self.topology is Topology.STANDALONE:
            return 0.0
        return boiler_setpoint(self.plant.boiler, self.outdoor)

    def gateway_ch_enable(self) -> bool | None:
        """The CH enable the gateway sends the boiler ("Central heating 1" on its boiler
        device)."""
        return self.last.demand if self.gateway_reachable() else None

    def gateway_pressure(self) -> float | None:
        """The boiler's water pressure as ``opentherm_gw`` shows it (ID 18): 0.0 from a gateway
        reset until the gateway's own poll reads it again; ``None`` while out of reach."""
        if not self.gateway_reachable():
            return None
        if self.gateway_pressure_from is not None and self.t < self.gateway_pressure_from:
            return 0.0
        return self.last.pressure

    def gateway_fault(self, fault: str | None = None) -> bool | None:
        """The boiler's fault indication (ID 0, in every status report) — or, with ``fault``,
        that fault's own flag (ID 5, read once per new fault and kept after it clears) — as
        ``opentherm_gw`` shows it; ``None`` while out of reach."""
        if not self.gateway_reachable():
            return None
        return bool(self.faults) if fault is None else fault in self.gateway_fault_flags

    def has_tank(self) -> bool:
        return self.tank is not None

    def gateway_dhw_temperature(self) -> float | None:
        """The tank's temperature as the boiler reports it (ID 26); ``None`` while the gateway
        is out of reach or there is no tank."""
        if self.tank is None or not self.gateway_reachable():
            return None
        return self.tank.temperature

    def gateway_dhw_setpoint(self) -> float | None:
        """The hot-water setpoint the boiler confirms (ID 56); ``None`` as above."""
        if self.tank is None or not self.gateway_reachable():
            return None
        return self.tank.confirmed()

    def gateway_dhw_enabled(self) -> bool | None:
        """Hot water enabled as the gateway passes it to the boiler (ID 0's master bit)."""
        return self.dhw_enable if self.gateway_reachable() else None

    def gateway_counter(self, counter: str) -> int | None:
        """One of the boiler's ignition counts (``COUNTERS``) as the gateway shows it: 0 from
        its reset until its poll reads it again, as its pressure; ``None`` while out of reach."""
        if not self.gateway_reachable():
            return None
        if self.gateway_pressure_from is not None and self.t < self.gateway_pressure_from:
            return 0
        return self.counters[counter]

    def wall_setpoint(self) -> float | None:
        """The wall thermostat's room setpoint, as an OpenTherm thermostat sends it (ID 16)."""
        if self.wall is None or self.wall.kind is not WallKind.OPENTHERM:
            return None
        return self.wall.setpoint(self.t)

    def wall_room(self) -> float | None:
        if self.wall is None or self.wall.kind is not WallKind.OPENTHERM:
            return None
        return self.wall.room

    # --- command paths ----------------------------------------------------------------------

    def _catch_up(self, now: float) -> None:
        """A command arrives at ``now``: the plant is stepped up to then first, so the
        acknowledgement it gets is not taken over by an exchange that came before it."""
        if now - self.t > 1e-9:
            self.advance(now)

    def _gateway_takes(self) -> bool:
        """The gateway's commands are dropped while it is out of reach (``opentherm_gw``'s
        services return all the same) or every write is dropped before the boiler
        (``ignore_writes``; a boiler that ignores what the gateway sends is
        ``plant.boiler_ignores_override``, PB-91)."""
        return self.gateway_reachable() and not self.ignore_writes

    def gateway_setpoint(self, now: float, value: float) -> None:
        """``CS=``: 0 cancels; 8 °C or more lapses unless repeated; below 8 °C never lapses.
        The gateway acknowledges it at once."""
        self._catch_up(now)
        self.commands.gateway.append((now, "setpoint", value))
        if not self._gateway_takes():
            return
        if value == 0:
            self.gateway_ack = value
            self.plant.clear_override()
        else:
            taken = self._clipped(value)
            self.gateway_ack = taken
            self.plant.set_setpoint(now, taken, holds=value < GATEWAY_MIN_EXPIRING)

    def gateway_heating(self, now: float, on: bool) -> None:
        """``CH=``: sets or clears the gateway's CH-off flag (PIC 6.6), which survives ``CS=0``
        until ``CH=1`` or a reset; it does not renew the control setpoint's one-minute
        vigilance."""
        self._catch_up(now)
        self.commands.gateway.append((now, "ch", on))
        self.commands.ch_writes += 1
        if not self._gateway_takes():
            return
        self.plant.gateway_ch_off = not on

    def gateway_hot_water(self, now: float, value: object) -> None:
        """``HW=``: stored in the gateway's memory; the plugin must never send it."""
        self._catch_up(now)
        self.commands.gateway.append((now, "hot_water", value))
        self.commands.dhw_enable_writes += 1
        if self.gateway_reachable():
            self.dhw_enable = value not in (0, "0", False)

    def gateway_max_modulation(self, now: float, level: int) -> None:
        """``MM=``: the boiler's modulation capped, 0–100 %; −1 clears it."""
        self._catch_up(now)
        self.commands.gateway.append((now, "max_modulation", level))
        if self._gateway_takes():
            self.plant.max_modulation = None if level < 0 else float(level)

    def gateway_command(self, now: float, command: str, argument: str) -> None:
        """A transparent command, recorded; ``CS``, ``CH``, ``MM`` and ``HW`` act as their own
        services do, and ``GW=R`` resets the gateway."""
        self._catch_up(now)
        self.commands.gateway.append((now, "command", f"{command}={argument}"))
        try:
            if command == "CS":
                self.gateway_setpoint(now, float(argument))
            elif command == "CH":
                self.gateway_heating(now, argument.strip() not in ("0", ""))
            elif command == "MM":
                self.gateway_max_modulation(now, int(argument))
            elif command == "HW":
                self.gateway_hot_water(now, argument)
            elif command == "GW" and argument.upper() == "R":
                self.reset_gateway(now)
        except ValueError:
            return  # the gateway answers a bad argument with an error and does nothing

    def reset_gateway(self, now: float) -> None:
        """The gateway restarts: out of reach for ``GATEWAY_RESET_S``, its overrides lost."""
        self._catch_up(now)
        self.commands.gateway.append((now, "reset", None))
        self.plant.reset_gateway()
        self.gateway_ack = None
        self.gateway_away_until = now + GATEWAY_RESET_S
        self.gateway_pressure_from = now + GATEWAY_RESET_S + GATEWAY_PRESSURE_POLL_S

    def _clipped(self, value: float) -> float:
        """The setpoint the boiler takes: its own limit, where a scenario set one."""
        return value if self.clip is None else min(value, self.clip)

    def device_reachable(self) -> bool:
        """The writable setpoint's device (entity path) is up — not restarting."""
        return self.device_away_until is None

    def entity_setpoint(self, now: float, value: float) -> None:
        self._catch_up(now)
        self.commands.entity.append((now, "setpoint", value))
        if self.config.write_type is WriteType.PERSISTENT:
            self.commands.persistent_writes += 1
        if self.ignore_writes or not self.external_control or not self.device_reachable():
            return
        self._take_setpoint(now, value)

    def _take_setpoint(self, now: float, value: float) -> None:
        """What the device does with a setpoint: its own "off" stops heating (T9: EMS-ESP's 0, at
        or below the file's ``off_setpoint_c``), the hand-back value releases, any other is taken
        — each of the setpoint's write type, so "off" lapses as any setpoint."""
        holds = self.config.write_type is not WriteType.EXPIRING
        device = self.config.device
        if device is not None and device.off_setpoint is not None and value <= device.off_setpoint:
            self.plant.set_setpoint(now, value, holds=holds, stops=True)
        elif value == self.config.hand_back_value:
            self.plant.clear_override()
        else:
            self.plant.set_setpoint(now, self._clipped(value), holds=holds)

    def entity_heating(self, now: float, on: bool) -> None:
        """The heating switch, with its own write type; it never renews the setpoint's
        override."""
        self._catch_up(now)
        self.commands.entity.append((now, "ch", on))
        self.commands.ch_writes += 1
        if self.config.ch_write_type is WriteType.PERSISTENT:
            self.commands.persistent_writes += 1
        if self.ignore_writes or not self.external_control or not self.device_reachable():
            return
        holds = self.config.ch_write_type is not WriteType.EXPIRING
        self.plant.set_heating(now, on, holds=holds)

    def set_external_control(self, now: float, on: bool) -> None:
        self._catch_up(now)
        self.commands.entity.append((now, "external_control", on))
        self.external_control = on
        if not on:
            self.plant.clear_override()

    def relay_command(self, now: float, on: bool) -> None:
        """The relay switched by Home Assistant (the plugin, or the test itself)."""
        self._catch_up(now)
        if self.relay is None:
            raise ValueError("no relay in this installation")
        self.relay.command(now, on)

    # --- scenarios --------------------------------------------------------------------------

    def drop_override(self) -> None:
        """The boiler drops the override once, with no trace of an outage (decision 6's single
        untraced fall-back): back on its own regulation until the next write."""
        self.plant.clear_override()
        self.gateway_ack = None

    def restart_device(self, now: float, seconds: float = GATEWAY_RESET_S) -> None:
        """The writable setpoint's device restarts (an ESPHome-like master, S-13): out of reach
        for ``seconds``, then back with what it was given lost — the setpoint and its heating
        switch at their own defaults: the setpoint at its initial value, where the configuration
        gives one (T9), as a write of the device's own."""
        self._catch_up(now)
        self.plant.clear_override()
        self.plant.heating = self.plant.heating_at = None
        self.device_away_until = now + seconds
        self.device_restarts += 1

    def _device_started(self, now: float) -> None:
        """The restarted device back: its setpoint at its initial value, where it has one."""
        initial = self.config.initial_setpoint
        if initial is not None and not self.ignore_writes and self.external_control:
            self._take_setpoint(now, initial)

    def set_device(self, device: DeviceBehaviour | None, initial_setpoint: float | None) -> None:
        """The writable setpoint's device changed in place (J4: one instance for each, T9): as
        ``device`` describes it on top of the configuration's own write types and lapse — those
        alone where it is ``None`` — with ``initial_setpoint`` after a restart. A write type set
        by ``set_write_type`` since goes back to the configuration's."""
        self.config = with_device(
            replace(self.configured, device=device, initial_setpoint=initial_setpoint)
        )
        self.plant.override_expires_s = self.config.override_expires_s

    def start_dhw(self, now: float, minutes: float) -> None:
        self.dhw_until = now + minutes * 60.0

    # --- the tank and the ignition counts (J4's hot-water request and counters scenarios) ---

    def _tank(self) -> Tank:
        if self.tank is None:
            raise ValueError("no hot-water tank in this installation")
        return self.tank

    def dhw_setpoint_write(self, now: float, value: float) -> None:
        """The tank's setpoint written through the user's entity: the boiler takes it at once
        and follows it live (``tank.Tank.write``)."""
        self._catch_up(now)
        self._tank().write(now, value)

    def draw_hot_water(self, now: float, minutes: float, l_per_min: float | None = None) -> None:
        self._catch_up(now)
        self._tank().draw(now, minutes, l_per_min)

    def set_tank(
        self,
        now: float,
        temperature: float | None = None,
        setpoint: float | None = None,
        difference_k: float | None = None,
    ) -> None:
        """The tank's temperature set at once, or the boiler's own setpoint or switch-on
        difference changed at its panel — none of them a write through the user's entity."""
        self._catch_up(now)
        tank = self._tank()
        if temperature is not None:
            tank.temperature = temperature
        if setpoint is not None:
            tank.setpoint = tank.bounded(setpoint)
        if difference_k is not None:
            tank.difference_k = difference_k

    def hold_charge(self, held: bool) -> None:
        self._tank().held = held

    def freeze_dhw_setpoint(self, frozen: bool, after_writes: int = 0) -> None:
        tank = self._tank()
        if frozen:
            tank.freeze(after_writes)
        else:
            tank.thaw()

    def ignition_faults(self, failed_starts: int = 0, flame_losses: int = 0) -> None:
        """Failed burner starts and flame losses, each raising the boiler's own count."""
        for counter, added in (("failed_ignitions", failed_starts), ("flame_losses", flame_losses)):
            self.counters[counter] = (self.counters[counter] + added) % COUNTER_WRAP

    def reset_counters(self) -> None:
        """The ignition counts reset at the boiler, as a service technician resets them."""
        self.counters = dict.fromkeys(COUNTERS, 0)

    def memory(self) -> dict[str, Any]:
        """What the boiler and its gateway keep through a restart and a crash: the tank's
        setpoint and its writes, the ignition counts and the gateway's restarts — and, with a
        mixing circuit, its valve's command or its controller's target, as those devices keep
        them."""
        kept: dict[str, Any] = {
            "tank": None if self.tank is None else self.tank.memory(),
            "counters": dict(self.counters),
            "gateway_restarts": self.gateway_restarts,
        }
        mixing = self.plant.own_layout.mixing  # the configuration's, also while others are fitted
        if mixing is not None:
            kept["mixing"] = mixing.memory()
        return kept

    def restore(self, data: object) -> None:
        """Back from what ``memory`` kept; what it cannot read stays at the start's."""
        if not isinstance(data, Mapping):
            return
        tank = data.get("tank")
        if self.tank is not None and isinstance(tank, Mapping):
            self.tank.restore(tank)
        counters = data.get("counters")
        if isinstance(counters, Mapping):
            for counter in COUNTERS:
                value = counters.get(counter)
                if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                    self.counters[counter] = value % COUNTER_WRAP
        restarts = data.get("gateway_restarts")
        if isinstance(restarts, int) and not isinstance(restarts, bool) and restarts >= 0:
            self.gateway_restarts = restarts
        mixing = data.get("mixing")
        if self.mixing is not None and isinstance(mixing, Mapping):
            self.mixing.restore(mixing)
        self.last = self._run(0.0)

    def set_topology(self, topology: Topology) -> None:
        """A gateway with or without a thermostat behind it (J4). A wall thermostat or relay
        decides what passes without an override, so there the switch is refused (PB-89)."""
        if self.relay is not None or self.wall is not None:
            raise ValueError("the topology cannot change with a wall thermostat or relay")
        self.topology = topology
        self.plant.without_override = (
            WithoutOverride.OFF if topology is Topology.STANDALONE else WithoutOverride.OWN_CURVE
        )

    def set_zone_target(self, zone_id: str, target: float) -> None:
        self.plant.targets[self._index[zone_id]] = target

    def set_zone_mode(self, zone_id: str, mode: ZoneMode) -> None:
        self.modes[zone_id] = mode

    def set_room(self, zone_id: str, temperature: float) -> None:
        """A room's temperature set at once — a window left open in frost, say — from which the
        plant goes on as before (J4's frost scenarios in the test Home Assistant)."""
        self.plant.room[self._index[zone_id]] = temperature

    def set_fault(self, fault: str, on: bool) -> None:
        if fault not in FAULTS:
            raise ValueError(f"unknown fault {fault}")
        if on:
            self.faults.add(fault)
            # The gateway reads a fault's flags once per new fault and keeps them after it clears
            # (Q3.9): its flags show the last fault's, not the boiler's state now.
            self.gateway_fault_flags = set(self.faults)
        else:
            self.faults.discard(fault)

    def room(self, zone_id: str) -> float:
        return self.plant.room[self._index[zone_id]]

    def freeze_room(self, zone_id: str, frozen: bool) -> None:
        """A room's thermometer frozen at what it shows now, or thawed (I12.31): it stays
        available and stops changing, as a sensor stuck on its last value does, so VT's own
        safety delay — not the plugin's thermometer rule — notices it."""
        if frozen:
            self.frozen_rooms.setdefault(zone_id, round(self.room(zone_id), 2))
        else:
            self.frozen_rooms.pop(zone_id, None)

    def room_shown(self, zone_id: str) -> float:
        """What the room's thermometer shows: its frozen value, else the room's."""
        return self.frozen_rooms.get(zone_id, self.room(zone_id))

    def set_window(self, zone_id: str, open_: bool) -> None:
        """A room's window opened or closed (I12.26): its sensor shows it, and the room loses
        heat faster while it is open."""
        self.plant.window_open[self._index[zone_id]] = open_

    def window(self, zone_id: str) -> bool:
        return self.plant.window_open[self._index[zone_id]]

    def opening(self, zone_id: str) -> float:
        return self.last.openings[self._index[zone_id]]

    def on_percent(self, zone_id: str) -> float | None:
        """A TPI zone's on-percent of its current cycle; ``None`` for other valves."""
        if self.config.valves is not Valves.TPI:
            return None
        if self.modes[zone_id] is not ZoneMode.HEAT:
            return 0.0
        return self.tpi[zone_id].percent

    # --- the circuit behind a mixing valve (I28.6) ------------------------------------------

    @property
    def mixing(self) -> MixingCircuit | None:
        return self.plant.mixing

    def _mixing(self, drive: MixingDrive | None = None) -> MixingCircuit:
        """The mixing circuit — driven as ``drive``, where one is named —, refused where there is
        none (as the tank's and the relay's changes are)."""
        circuit = self.plant.mixing
        if circuit is None:
            raise ValueError("no mixing circuit in this installation")
        if drive is not None and circuit.drive is not drive:
            raise ValueError(f"the mixing valve is not driven by a {drive.value}")
        return circuit

    def mixing_position_write(self, now: float, value: float) -> None:
        """Drive B: the valve's position written, 0–100 %; the valve moves to it at its own
        speed — stuck, it stays where it is. A value that is not a number changes nothing."""
        self._catch_up(now)
        circuit = self._mixing(MixingDrive.POSITION)
        self.mixing_writes.append((now, "position", value))
        if math.isfinite(value):
            circuit.valve.command = min(100.0, max(0.0, value))

    def mixing_target_write(self, now: float, value: float) -> bool:
        """Drive A: the controller's target written; ``False`` where the controller ignores it."""
        self._catch_up(now)
        circuit = self._mixing(MixingDrive.TARGET)
        self.mixing_writes.append((now, "target", value))
        assert circuit.controller is not None
        return circuit.controller.write(value)

    def stick_mixing_valve(self, stuck: bool) -> None:
        """The valve stuck where it is, or free again (it then moves on to its command)."""
        self._mixing().valve.stuck = stuck

    def ignore_mixing_target(self, ignored: bool, read_back: bool = False) -> None:
        """The controller ignores the targets written, or takes them again from the next write;
        ``read_back``: its entity then shows the target the controller keeps, the write undone."""
        circuit = self._mixing(MixingDrive.TARGET)
        assert circuit.controller is not None
        circuit.controller.ignored = ignored
        self.mixing_read_back = ignored and read_back

    # --- the circuits fitted, the one the boiler mixes itself, its lowest water (L74) --------

    def _check_second(self, circuits: Sequence[Setup]) -> None:
        if not self.config.second_circuit and any(
            isinstance(setup, BoilerMixedSetup) for setup in circuits
        ):
            raise ValueError(
                "a circuit the boiler mixes needs second_circuit: true in the configuration"
            )

    def set_circuits(self, now: float, circuits: Sequence[Setup]) -> None:
        """Every circuit replaced in place by ``circuits``, or, without any, the configuration's
        own put back as they stood (``Plant.fit_circuits``); ``ValueError`` changes nothing."""
        self._check_second(circuits)
        self._catch_up(now)
        self.plant.fit_circuits(circuits)

    @property
    def second(self) -> BoilerMixedCircuit | None:
        return self.plant.second

    def _second(self) -> BoilerMixedCircuit:
        if self.plant.second is None:
            raise ValueError("no circuit the boiler mixes itself in this installation")
        return self.plant.second

    def second_active(self) -> bool:
        """The second circuit runs: switched on, there, not failed, and the boiler heating (not
        during hot water)."""
        second = self.plant.second
        if second is None or not second.running or self.last.dhw:
            return False
        return second.device is SecondKind.BOILER or self.last.demand

    def second_setpoint_write(self, now: float, value: float) -> None:
        self._catch_up(now)
        second = self._second()
        self.second_writes.append((now, "setpoint", value))
        second.write(value)

    def second_heating_write(self, now: float, on: bool) -> None:
        self._catch_up(now)
        second = self._second()
        self.second_writes.append((now, "heating", on))
        second.on = on

    def set_second(
        self,
        now: float,
        present: bool | None = None,
        runs: bool | None = None,
        ignores_writes: bool | None = None,
        available: bool | None = None,
    ) -> None:
        """The second circuit's faults; what is ``None`` keeps its value."""
        self._catch_up(now)
        second = self._second()
        if present is not None:
            second.present = present
        if runs is not None:
            second.runs = runs
        if ignores_writes is not None:
            second.ignores_writes = ignores_writes
        if available is not None:
            second.available = available

    def set_boiler(self, profile: str) -> None:
        """Another boiler fitted in place; the lowest water set stays."""
        lowest = self.plant.boiler.lowest_water
        self.plant.boiler = replace(BOILERS[profile], lowest_water=lowest)

    def set_lowest_water(self, now: float, lowest: float | None, shown: bool = True) -> None:
        """The boiler's own lowest heating water, or none; ``shown``: its setpoint reads back
        raised to it."""
        self._catch_up(now)
        self.plant.boiler = replace(self.plant.boiler, lowest_water=lowest)
        self.lowest_water_shown = shown
