"""Boiler simulator for the test Home Assistant only — never part of a release.

A simulated boiler, water loop, house and zones (``plant``) behind entities like a real
installation's: boiler signals, room temperatures, zone valve switches for VT's thermostats, a
weather entity, a writable flow setpoint with an external-control switch and a heating switch,
and optionally a relay on an on/off boiler's room-thermostat terminals. The OpenTherm Gateway
path is the test-only stub integration ``opentherm_gw`` beside this one (P-37), which forwards
its services to this hub and shows the gateway's read-back; optionally the OTGW firmware's MQTT
commands are taken too. Scenario services change the weather, fail a signal, start hot water,
let another controller write, make the boiler ignore writes, refuse ID 1, clip the setpoint or
drop the override once, switch a zone off, restart the gateway or the setpoint's device, restart
the relay, cut its Wi-Fi or switch it from outside, change the wall thermostat's setting by hand,
and raise a boiler fault — decision 6's classes and J4's scenarios, reachable in the test Home
Assistant (P-114). With a hot-water tank (``tank:``), its writable setpoint and switch-on
difference, and services that draw hot water, set the tank, hold its charge and freeze the
setpoint the boiler confirms; the boiler's ignition counts rise and reset by services too. What a
boiler and its gateway keep through a restart and a crash — the tank's setpoint, the ignition
counts, the gateway's count of its restarts (W29) — is stored at each change
(``boiler_sim.memory``). The writable setpoint's device may follow one of the plugin's device
files (``device:``, T9): a setpoint that lapses at the file's time, one held until a restart,
"off" as the file's setpoint; ``set_device`` changes it in place.
With a circuit behind a mixing valve (``mixing:``, I28.6), its rooms heated from the circuit's
water, the mixed water and the circuit's return, the valve's position, and either the valve's
writable position (drive B, ``position``) or a built-in controller's writable target (drive A,
``target``); services stick the valve and make the controller ignore its target.
With circuits of their own water (``circuits:``, L74): fed straight by a pump, behind a fixed
thermostatic valve, or — with ``second_circuit: true``, which makes its entities — mixed by the
boiler itself or its mixer module. ``set_circuits`` replaces every circuit in place, the mixing
one included, and without a list puts the YAML's back; ``set_second_circuit`` sets the faults of
the one the boiler mixes. The boiler's own lowest water: ``lowest_water:``, or
``set_lowest_water``.
Set up from YAML (``boiler_sim:``).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

import voluptuous as vol
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Event, HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.discovery import async_load_platform
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util

from .circuits import BoilerMixedSetup, FixedValveSetup, PumpedSetup, SecondKind, Setup
from .device import DeviceFileError, read_device
from .mixing import MixingDrive, MixingSetup
from .profiles import BOILERS
from .relay import RelayModel, StartUp
from .simulation import (
    FAULTS,
    ZONE_LAYOUTS,
    DeviceBehaviour,
    RelaySetup,
    SimConfig,
    Simulation,
    Topology,
    Valves,
    WriteType,
    ZoneMode,
)
from .tank import TankSetup
from .thermostat import WallKind

_LOGGER = logging.getLogger(__name__)
DOMAIN = "boiler_sim"
# What the boiler and its gateway keep through a restart (``Simulation.memory``).
MEMORY_KEY = f"{DOMAIN}.memory"
MEMORY_VERSION = 1
PLATFORMS = ("sensor", "binary_sensor", "number", "switch", "weather")
# Where a write is ignored or limited (PB-91): before the boiler, unacknowledged, or in the
# boiler behind a gateway that acknowledges and shows it.
WHERE = ("gateway", "boiler")
SIGNALS = (
    "flame",
    "flow",
    "return",
    "modulation",
    "ch_setpoint",
    "dhw_active",
    "pressure",
    "outdoor",
    "ch_active",
    "pump_running",
    "weather",
    # The gateway out of reach: the stub's entities unavailable, its commands dropped.
    "gateway",
    # The gateway's whole link lost: as "gateway", and every boiler signal it carries goes with
    # it (PB-93; ``simulation.GATEWAY_CARRIED``).
    "gateway_all",
    # The relay reports no state ("unknown") while it stays available.
    "relay",
    # The flow setpoint entity alone unavailable, the device holding what it was given (J4's N6).
    "flow_setpoint",
    # The wall thermostat's room setpoint (ID 16), as the gateway's thermostat device shows it.
    "thermostat_setpoint",
    *FAULTS,
    "fault_indication",
    # I28.6, with a mixing circuit: the mixed water's and the circuit's return's sensors, and the
    # valve's writable position or its controller's writable target — the entity alone, the
    # device going on (the controller keeps its own probe).
    "mixed_water",
    "mixing_return",
    "mixing_valve",
    "mixing_target",
)

_RELAY = vol.Schema(
    {
        vol.Optional("start_up", default=StartUp.OFF.value): vol.In([s.value for s in StartUp]),
        vol.Optional("off_timer_min"): vol.All(vol.Coerce(float), vol.Range(min=1, max=120)),
        vol.Optional("timer_restarts_on_repeat", default=True): cv.boolean,
        vol.Optional("assumed_state", default=False): cv.boolean,
    }
)

_SETPOINT = vol.All(vol.Coerce(float), vol.Range(min=0, max=90))

_TANK = vol.Schema(
    {
        vol.Optional("setpoint", default=50.0): vol.Coerce(float),
        vol.Optional("difference", default=5.0): vol.All(
            vol.Coerce(float), vol.Range(min=1, max=20)
        ),
        vol.Optional("temperature", default=48.0): vol.Coerce(float),
        vol.Optional("volume_l", default=150.0): vol.All(vol.Coerce(float), vol.Range(min=20)),
        vol.Optional("setpoint_min", default=40.0): vol.Coerce(float),
        vol.Optional("setpoint_max", default=65.0): vol.Coerce(float),
        vol.Optional("draw_l_per_min", default=8.0): vol.All(vol.Coerce(float), vol.Range(min=0)),
        vol.Optional("loss_k_per_h", default=0.0): vol.All(vol.Coerce(float), vol.Range(min=0)),
    }
)

# I28.6: a circuit behind a mixing valve — its rooms by the layout's zone IDs, its drive, the
# valve's full-stroke time and starting position, the controller's starting target and limits,
# and the circuit's flow (at most the boiler pump's, 1 kW/K in every profile) and water.
_MIXING = vol.Schema(
    {
        vol.Required("zones"): vol.All(cv.ensure_list, [cv.string], vol.Length(min=1)),
        vol.Optional("drive", default=MixingDrive.TARGET.value): vol.In(
            [d.value for d in MixingDrive]
        ),
        vol.Optional("full_stroke_s", default=120.0): vol.All(
            vol.Coerce(float), vol.Range(min=10, max=600)
        ),
        vol.Optional("position", default=0.0): vol.All(
            vol.Coerce(float), vol.Range(min=0, max=100)
        ),
        vol.Optional("target", default=30.0): vol.All(vol.Coerce(float), vol.Range(min=5, max=90)),
        vol.Optional("target_min", default=20.0): vol.All(
            vol.Coerce(float), vol.Range(min=5, max=90)
        ),
        vol.Optional("target_max", default=55.0): vol.All(
            vol.Coerce(float), vol.Range(min=5, max=90)
        ),
        vol.Optional("flow_kw_per_k", default=0.6): vol.All(
            vol.Coerce(float), vol.Range(min=0.1, max=1.0)
        ),
        vol.Optional("water_l", default=50.0): vol.All(
            vol.Coerce(float), vol.Range(min=5, max=500)
        ),
    }
)

# L74: a circuit with water of its own, in the YAML's ``circuits`` and in ``set_circuits`` alike;
# what is left out takes the setup's own default (``circuits.py``).
_CIRCUIT = {
    vol.Required("kind"): cv.string,
    vol.Required("id"): cv.string,
    vol.Required("zones"): vol.All(cv.ensure_list, [cv.string], vol.Length(min=1)),
    vol.Optional("flow_kw_per_k"): vol.All(vol.Coerce(float), vol.Range(min=0.1, max=1.0)),
    vol.Optional("water_l"): vol.All(vol.Coerce(float), vol.Range(min=5, max=500)),
}
_CIRCUITS = vol.Schema(
    vol.All(
        cv.ensure_list,
        [
            cv.key_value_schemas(
                "kind",
                {
                    "straight": vol.Schema(_CIRCUIT),
                    "fixed_valve": vol.Schema(
                        {
                            **_CIRCUIT,
                            vol.Required("setting"): vol.All(
                                vol.Coerce(float), vol.Range(min=5, max=90)
                            ),
                            vol.Optional("max_share"): vol.All(
                                vol.Coerce(float), vol.Range(min=0.01, max=1.0)
                            ),
                            vol.Optional("tau_s"): vol.All(
                                vol.Coerce(float), vol.Range(min=1, max=3600)
                            ),
                        }
                    ),
                    "boiler_mixed": vol.Schema(
                        {
                            **_CIRCUIT,
                            vol.Required("device"): vol.In([d.value for d in SecondKind]),
                        }
                    ),
                },
            )
        ],
    )
)
_LOWEST_WATER = vol.All(vol.Coerce(float), vol.Range(min=20, max=70))

CONFIG_SCHEMA = vol.Schema(
    {
        DOMAIN: vol.Schema(
            {
                vol.Optional("boiler", default="condensing_small"): cv.string,
                vol.Optional("house", default="average"): cv.string,
                vol.Optional("zones", default="radiators"): vol.In(list(ZONE_LAYOUTS)),
                vol.Optional("valves", default=Valves.THERMOSTATIC.value): vol.In(
                    [v.value for v in Valves]
                ),
                vol.Optional("topology", default=Topology.WITH_THERMOSTAT.value): vol.In(
                    [t.value for t in Topology]
                ),
                vol.Optional("write_type", default=WriteType.EXPIRING.value): vol.In(
                    [w.value for w in WriteType]
                ),
                vol.Optional("ch_write_type", default=WriteType.HELD.value): vol.In(
                    [w.value for w in WriteType]
                ),
                vol.Optional("outdoor", default=3.0): vol.Coerce(float),
                vol.Optional("step_seconds", default=10): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=60)
                ),
                vol.Optional("gateway_id", default="sim"): cv.string,
                vol.Optional("mqtt_topic"): cv.string,
                vol.Optional("wall_thermostat"): vol.In([k.value for k in WallKind]),
                vol.Optional("relay"): _RELAY,
                vol.Optional("tank"): _TANK,
                vol.Optional("restart_lockout_s"): vol.All(
                    vol.Coerce(float), vol.Range(min=0, max=3600)
                ),
                # T9: one of the plugin's device files, by name (``ems_esp``,
                # ``esphome_opentherm``), and what the device starts from after a restart.
                vol.Optional("device"): cv.string,
                vol.Optional("initial_setpoint"): _SETPOINT,
                vol.Optional("mixing"): _MIXING,
                vol.Optional("circuits"): _CIRCUITS,
                vol.Optional("second_circuit", default=False): cv.boolean,
                vol.Optional("lowest_water"): _LOWEST_WATER,
            }
        )
    },
    extra=vol.ALLOW_EXTRA,
)


def sim_config(conf: dict[str, Any], device: DeviceBehaviour | None = None) -> SimConfig:
    """The simulated installation from the component's YAML; ``device``: its device file, read
    (``device.read_device``)."""
    relay_conf = conf.get("relay")
    relay = None
    if relay_conf is not None:
        timer = relay_conf.get("off_timer_min")
        relay = RelaySetup(
            start_up=StartUp(relay_conf["start_up"]),
            off_timer_s=None if timer is None else float(timer) * 60.0,
            timer_restarts_on_repeat=relay_conf["timer_restarts_on_repeat"],
            assumed_state=relay_conf["assumed_state"],
        )
    wall = conf.get("wall_thermostat")
    tank_conf = conf.get("tank")
    tank = (
        None
        if tank_conf is None
        else TankSetup(
            setpoint=tank_conf["setpoint"],
            difference_k=tank_conf["difference"],
            temperature=tank_conf["temperature"],
            volume_l=tank_conf["volume_l"],
            setpoint_min=tank_conf["setpoint_min"],
            setpoint_max=tank_conf["setpoint_max"],
            draw_l_per_min=tank_conf["draw_l_per_min"],
            loss_k_per_h=tank_conf["loss_k_per_h"],
        )
    )
    return SimConfig(
        boiler=conf["boiler"],
        house=conf["house"],
        zones=conf["zones"],
        valves=Valves(conf["valves"]),
        topology=Topology(conf["topology"]),
        write_type=WriteType(conf["write_type"]),
        ch_write_type=WriteType(conf["ch_write_type"]),
        outdoor=conf["outdoor"],
        wall_thermostat=None if wall is None else WallKind(wall),
        relay=relay,
        restart_lockout_s=conf.get("restart_lockout_s"),
        tank=tank,
        device=device,
        initial_setpoint=conf.get("initial_setpoint"),
        mixing=mixing_setup(conf.get("mixing")),
        circuits=circuit_setups(conf.get("circuits", ())),
        second_circuit=conf.get("second_circuit", False),
        lowest_water=conf.get("lowest_water"),
    )


def circuit_setups(circuits: Iterable[dict[str, Any]]) -> tuple[Setup, ...]:
    """The circuits of a list that passed ``_CIRCUITS``; ``ValueError`` where a circuit's values
    contradict each other (a room named twice)."""
    setups: list[Setup] = []
    for conf in circuits:
        values = {key: value for key, value in conf.items() if key not in ("kind", "id", "zones")}
        name, zones = conf["id"], tuple(conf["zones"])
        if conf["kind"] == "straight":
            setups.append(PumpedSetup(name, zones, **values))
        elif conf["kind"] == "fixed_valve":
            setups.append(FixedValveSetup(name, zones, **values))
        else:
            device = SecondKind(values.pop("device"))
            setups.append(BoilerMixedSetup(name, zones, device, **values))
    return tuple(setups)


def mixing_setup(conf: dict[str, Any] | None) -> MixingSetup | None:
    """The mixing circuit from the component's YAML; ``ValueError`` where its values contradict
    each other (a target outside its limits, a room named twice)."""
    if conf is None:
        return None
    return MixingSetup(
        zones=tuple(conf["zones"]),
        drive=MixingDrive(conf["drive"]),
        full_stroke_s=conf["full_stroke_s"],
        position=conf["position"],
        target=conf["target"],
        target_min=conf["target_min"],
        target_max=conf["target_max"],
        flow_kw_per_k=conf["flow_kw_per_k"],
        water_l=conf["water_l"],
    )


class SimHub:
    """The simulation in Home Assistant: its clock, services and entity updates."""

    def __init__(self, hass: HomeAssistant, simulation: Simulation, conf: dict[str, Any]) -> None:
        self.hass = hass
        self.sim = simulation
        self.conf = conf
        self._listeners: list[Callable[[], None]] = []
        self.memory: Store[dict[str, Any]] = Store(hass, MEMORY_VERSION, MEMORY_KEY)

    @property
    def gateway_id(self) -> str:
        return str(self.conf.get("gateway_id", "sim"))

    def add_listener(self, update: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    @callback
    def refresh(self, _now: datetime | None = None) -> None:
        restarts = self.sim.gateway_restarts
        self.sim.advance(dt_util.utcnow().timestamp())
        if self.sim.gateway_restarts != restarts:  # W29: kept through a crash, as the rest
            self.hass.async_create_task(self.async_remember())
        for update in list(self._listeners):
            update()

    def now(self) -> float:
        return dt_util.utcnow().timestamp()

    async def async_remember(self) -> None:
        """What the boiler and its gateway keep, stored at once: a crash right after a write
        finds it (Home Assistant's own restore states are written only every 15 minutes)."""
        await self.memory.async_save(self.sim.memory())


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    conf = config.get(DOMAIN)
    if conf is None:
        return True
    device = None
    if conf.get("device"):
        try:
            device = await hass.async_add_executor_job(read_device, conf["device"])
        except DeviceFileError as err:
            _LOGGER.error("The simulator's device: %s", err)
            return False
    try:
        simulation = Simulation(sim_config(conf, device), dt_util.utcnow().timestamp())
    except ValueError as err:  # a circuit whose values contradict the rest
        _LOGGER.error("The simulator's configuration: %s", err)
        return False
    hub = SimHub(hass, simulation, conf)
    hub.sim.restore(await hub.memory.async_load())
    hass.data[DOMAIN] = hub
    stop_clock = async_track_time_interval(
        hass, hub.refresh, timedelta(seconds=conf["step_seconds"])
    )

    @callback
    def stop(_event: Event) -> None:
        stop_clock()

    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, stop)
    _register_scenario_services(hass, hub)
    if conf.get("mqtt_topic"):
        await _async_subscribe_mqtt(hass, hub, conf["mqtt_topic"])
    for platform in PLATFORMS:
        hass.async_create_task(async_load_platform(hass, platform, DOMAIN, {}, config))
    return True


async def _async_subscribe_mqtt(hass: HomeAssistant, hub: SimHub, topic: str) -> None:
    """The OTGW firmware's commands on ``<topic>/ctrlsetpt``, ``<topic>/chenable`` and
    ``<topic>/maxmodulation``."""
    try:
        from homeassistant.components import mqtt
    except ImportError:
        _LOGGER.warning("MQTT is not available; the simulated firmware path is off")
        return

    @callback
    def on_message(message: Any) -> None:
        command = message.topic.rsplit("/", 1)[-1]
        payload = str(message.payload)
        try:
            if command == "ctrlsetpt":
                hub.sim.gateway_setpoint(hub.now(), float(payload))
            elif command == "chenable":
                hub.sim.gateway_heating(hub.now(), payload == "1")
            elif command == "maxmodulation":
                # A non-numeric MM= clears the cap (the gateway's documentation), as the plugin's
                # "-" does (I13.7).
                numeric = payload.strip().lstrip("-").replace(".", "", 1).isdigit()
                level = int(float(payload)) if numeric else -1
                hub.sim.gateway_max_modulation(hub.now(), level)
        except ValueError:
            _LOGGER.warning("The simulated firmware ignores %s=%s", command, payload)
        hub.refresh()

    await mqtt.async_subscribe(hass, f"{topic.strip('/')}/+", on_message)


def _register_scenario_services(hass: HomeAssistant, hub: SimHub) -> None:
    sim = hub.sim

    async def set_outdoor(call: ServiceCall) -> None:
        sim.outdoor = float(call.data["temperature"])
        hub.refresh()

    async def fail_signal(call: ServiceCall) -> None:
        signal = call.data["signal"]
        if call.data.get("failed", True):
            sim.failed.add(signal)
        else:
            sim.failed.discard(signal)
        hub.refresh()

    async def force_setpoint(call: ServiceCall) -> None:
        value = call.data.get("value")
        sim.forced = None if value is None else float(value)
        if value is None:
            sim.plant.clear_override()
        hub.refresh()

    async def ignore_writes(call: ServiceCall) -> None:
        # PB-91: "gateway" drops every write unacknowledged; "boiler" ignores what an
        # acknowledging gateway sends it, as a real OpenTherm Gateway shows it.
        enabled = bool(call.data.get("enabled", True))
        if call.data.get("at", "gateway") == "boiler":
            sim.plant.boiler_ignores_override = enabled
        else:
            sim.ignore_writes = enabled
        hub.refresh()

    async def refuse_id1(call: ServiceCall) -> None:
        sim.refuses_id1 = bool(call.data.get("enabled", True))
        hub.refresh()

    async def start_dhw(call: ServiceCall) -> None:
        sim.start_dhw(hub.now(), float(call.data.get("minutes", 10)))
        hub.refresh()

    async def set_topology(call: ServiceCall) -> None:
        try:
            sim.set_topology(Topology(call.data["topology"]))
        except ValueError as err:  # PB-89: not with a wall thermostat or relay
            raise ServiceValidationError(str(err)) from err
        hub.refresh()

    async def set_zone_mode(call: ServiceCall) -> None:
        sim.set_zone_mode(call.data["zone"], ZoneMode(call.data["mode"]))
        hub.refresh()

    async def set_room_temperature(call: ServiceCall) -> None:
        sim.set_room(call.data["zone"], float(call.data["temperature"]))
        hub.refresh()

    async def fail_room_sensor(call: ServiceCall) -> None:
        # I12.26: the room's thermometer unavailable, as a failed or flat sensor leaves it.
        key = f"{call.data['zone']}_temperature"
        if call.data.get("failed", True):
            sim.failed.add(key)
        else:
            sim.failed.discard(key)
        hub.refresh()

    async def freeze_room_sensor(call: ServiceCall) -> None:
        sim.freeze_room(call.data["zone"], bool(call.data.get("frozen", True)))
        hub.refresh()

    async def set_window(call: ServiceCall) -> None:
        sim.set_window(call.data["zone"], bool(call.data.get("open", True)))
        hub.refresh()

    async def reset_gateway(call: ServiceCall) -> None:
        sim.reset_gateway(hub.now())
        hub.refresh()

    async def drop_override(call: ServiceCall) -> None:
        sim.drop_override()
        hub.refresh()

    async def clip_setpoint(call: ServiceCall) -> None:
        value = call.data.get("value")
        clip = None if value is None else float(value)
        if call.data.get("at", "gateway") == "boiler":  # PB-91: behind the gateway, not shown
            sim.plant.boiler_clip = clip
        else:
            sim.clip = clip
        hub.refresh()

    async def restart_device(call: ServiceCall) -> None:
        sim.restart_device(hub.now(), float(call.data.get("seconds", 10)))
        hub.refresh()

    def relay() -> RelayModel:
        if sim.relay is None:
            raise ServiceValidationError("no relay in this installation")
        return sim.relay

    async def relay_restart(call: ServiceCall) -> None:
        relay().restart(hub.now(), reported=bool(call.data.get("reported", True)))
        hub.refresh()

    async def relay_wifi_loss(call: ServiceCall) -> None:
        relay().wifi_loss(hub.now(), float(call.data["minutes"]) * 60.0)
        hub.refresh()

    async def relay_switch(call: ServiceCall) -> None:
        relay().switch(hub.now(), bool(call.data["on"]))
        hub.refresh()

    async def relay_setup(call: ServiceCall) -> None:
        """The relay's own settings changed in place (J4: one instance for every variant)."""
        model = relay()
        if "start_up" in call.data:
            model.start_up = StartUp(call.data["start_up"])
        if "off_timer_min" in call.data:
            minutes = float(call.data["off_timer_min"])
            model.off_timer_s = minutes * 60.0 if minutes > 0 else None
            model.timer_from = hub.now() if model.on and minutes > 0 else None
        if "timer_restarts_on_repeat" in call.data:
            model.timer_restarts_on_repeat = bool(call.data["timer_restarts_on_repeat"])
        if "assumed_state" in call.data:
            model.assumed_state = bool(call.data["assumed_state"])
        hub.refresh()

    async def set_write_type(call: ServiceCall) -> None:
        """What the device does with a write, changed in place (J4: one instance for each)."""
        changes = {
            key: WriteType(call.data[key])
            for key in ("write_type", "ch_write_type")
            if key in call.data
        }
        sim.config = replace(sim.config, **changes)
        hub.refresh()

    async def set_device(call: ServiceCall) -> None:
        """T9: the writable setpoint's device as one of the plugin's device files describes it,
        in place (J4: a mode of the entity instance); without ``device``, the configuration's own
        again. ``initial_setpoint``: what it starts from after a restart, else the
        configuration's."""
        name = call.data.get("device")
        configured = sim.configured
        device = configured.device
        if name is not None:
            try:
                device = await hass.async_add_executor_job(read_device, name)
            except DeviceFileError as err:
                raise ServiceValidationError(str(err)) from err
        sim.set_device(device, call.data.get("initial_setpoint", configured.initial_setpoint))
        hub.refresh()

    async def set_boiler(call: ServiceCall) -> None:
        """Another boiler fitted in place (J4: the short-cycling boiler on a running instance);
        the lowest water set stays."""
        sim.set_boiler(call.data["profile"])
        hub.refresh()

    async def set_lockout(call: ServiceCall) -> None:
        """The boiler's restart wait, and, for W64 (the boiler's own pause), whether its pump
        stands in that wait once its overrun is over (``BoilerProfile.pump_stands_in_wait``).
        Real boilers differ: Vaillant's d.18 "Comfort" keeps the pump running, "Eco" does not.
        Left out, the option is the profile's own (no profile turns it on), as ``set_boiler``
        fits it."""
        sim.plant.boiler = replace(
            sim.plant.boiler,
            anti_cycle_s=float(call.data["seconds"]),
            pump_stands_in_wait=bool(call.data.get("pump_stands", False)),
        )
        hub.refresh()

    async def set_wall_setpoint(call: ServiceCall) -> None:
        """Without a temperature, the thermostat back on its program; ``hold``: the setting
        held through the program's switches (L34)."""
        if sim.wall is None:
            raise ServiceValidationError("no wall thermostat in this installation")
        if "temperature" not in call.data:
            sim.wall.resume_program()
        else:
            sim.wall.set_manual(
                hub.now(), float(call.data["temperature"]), bool(call.data.get("hold", False))
            )
        hub.refresh()

    async def set_fault(call: ServiceCall) -> None:
        sim.set_fault(call.data["fault"], bool(call.data.get("on", True)))
        hub.refresh()

    def where_fitted(change: Callable[[], None]) -> None:
        """A change of the tank or a circuit, refused where there is none, where the mixing valve
        is driven otherwise, or where new circuits contradict (as the relay's services are)."""
        try:
            change()
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err

    async def draw_hot_water(call: ServiceCall) -> None:
        minutes = float(call.data["minutes"])
        rate = call.data.get("litres_per_minute")
        where_fitted(lambda: sim.draw_hot_water(hub.now(), minutes, rate))
        hub.refresh()

    async def set_tank(call: ServiceCall) -> None:
        data = call.data
        where_fitted(
            lambda: sim.set_tank(
                hub.now(),
                temperature=data.get("temperature"),
                setpoint=data.get("setpoint"),
                difference_k=data.get("difference"),
            )
        )
        hub.refresh()
        await hub.async_remember()

    async def hold_dhw_charge(call: ServiceCall) -> None:
        where_fitted(lambda: sim.hold_charge(bool(call.data.get("held", True))))
        hub.refresh()

    async def freeze_dhw_setpoint(call: ServiceCall) -> None:
        frozen = bool(call.data.get("frozen", True))
        after = int(call.data.get("after_writes", 0))
        where_fitted(lambda: sim.freeze_dhw_setpoint(frozen, after))
        hub.refresh()

    async def ignition_faults(call: ServiceCall) -> None:
        sim.ignition_faults(
            int(call.data.get("failed_starts", 0)), int(call.data.get("flame_losses", 0))
        )
        hub.refresh()
        await hub.async_remember()

    async def reset_ignition_counters(call: ServiceCall) -> None:
        sim.reset_counters()
        hub.refresh()
        await hub.async_remember()

    async def stick_mixing_valve(call: ServiceCall) -> None:
        """I28.6: the mixing valve stuck where it is, commands arriving all the same."""
        where_fitted(lambda: sim.stick_mixing_valve(bool(call.data.get("stuck", True))))
        hub.refresh()

    async def ignore_mixing_target(call: ServiceCall) -> None:
        """I28.6: the controller ignores the targets written (drive A only)."""
        ignored = bool(call.data.get("enabled", True))
        read_back = bool(call.data.get("read_back", False))
        where_fitted(lambda: sim.ignore_mixing_target(ignored, read_back))
        hub.refresh()

    async def set_circuits(call: ServiceCall) -> None:
        """L74: every circuit replaced in place, or without any the YAML's own put back. The list
        is checked here, not in the service's schema, so that a wrong one is refused as any
        other contradiction is."""
        try:
            circuits = _CIRCUITS(call.data.get("circuits"))
        except vol.Invalid as err:
            raise ServiceValidationError(f"circuits: {err}") from err
        where_fitted(lambda: sim.set_circuits(hub.now(), circuit_setups(circuits)))
        hub.refresh()

    async def set_second_circuit(call: ServiceCall) -> None:
        """L74: the faults of the circuit the boiler mixes itself; what is left out stays."""
        where_fitted(lambda: sim.set_second(hub.now(), **call.data))
        hub.refresh()

    async def set_lowest_water(call: ServiceCall) -> None:
        """L74: the boiler's own lowest water; without a temperature, none."""
        shown = bool(call.data.get("shown", True))
        sim.set_lowest_water(hub.now(), call.data.get("temperature"), shown)
        hub.refresh()

    zone_ids = [zone.zone_id for zone in sim.zones]
    services = {
        "set_outdoor": (set_outdoor, {vol.Required("temperature"): vol.Coerce(float)}),
        "fail_signal": (
            fail_signal,
            {vol.Required("signal"): vol.In(SIGNALS), vol.Optional("failed"): cv.boolean},
        ),
        "force_setpoint": (
            force_setpoint,
            {vol.Optional("value"): vol.Any(None, vol.Coerce(float))},
        ),
        "ignore_writes": (
            ignore_writes,
            {vol.Optional("enabled"): cv.boolean, vol.Optional("at"): vol.In(WHERE)},
        ),
        "refuse_id1": (refuse_id1, {vol.Optional("enabled"): cv.boolean}),
        "start_dhw": (start_dhw, {vol.Optional("minutes"): vol.Coerce(float)}),
        "set_topology": (
            set_topology,
            {vol.Required("topology"): vol.In([t.value for t in Topology])},
        ),
        "set_zone_mode": (
            set_zone_mode,
            {
                vol.Required("zone"): vol.In(zone_ids),
                vol.Required("mode"): vol.In([m.value for m in ZoneMode]),
            },
        ),
        "set_room_temperature": (
            set_room_temperature,
            {
                vol.Required("zone"): vol.In(zone_ids),
                vol.Required("temperature"): vol.All(vol.Coerce(float), vol.Range(min=-30, max=40)),
            },
        ),
        "fail_room_sensor": (
            fail_room_sensor,
            {vol.Required("zone"): vol.In(zone_ids), vol.Optional("failed"): cv.boolean},
        ),
        "freeze_room_sensor": (
            freeze_room_sensor,
            {vol.Required("zone"): vol.In(zone_ids), vol.Optional("frozen"): cv.boolean},
        ),
        "set_window": (
            set_window,
            {vol.Required("zone"): vol.In(zone_ids), vol.Optional("open"): cv.boolean},
        ),
        "reset_gateway": (reset_gateway, {}),
        "drop_override": (drop_override, {}),
        "clip_setpoint": (
            clip_setpoint,
            {
                vol.Optional("value"): vol.Any(None, vol.All(vol.Coerce(float), vol.Range(0, 90))),
                vol.Optional("at"): vol.In(WHERE),
            },
        ),
        "restart_device": (
            restart_device,
            {vol.Optional("seconds"): vol.All(vol.Coerce(float), vol.Range(min=1, max=3600))},
        ),
        "relay_restart": (relay_restart, {vol.Optional("reported"): cv.boolean}),
        "relay_wifi_loss": (
            relay_wifi_loss,
            {vol.Required("minutes"): vol.All(vol.Coerce(float), vol.Range(min=0, max=1440))},
        ),
        "relay_switch": (relay_switch, {vol.Required("on"): cv.boolean}),
        "relay_setup": (
            relay_setup,
            {
                vol.Optional("start_up"): vol.In([s.value for s in StartUp]),
                vol.Optional("off_timer_min"): vol.All(
                    vol.Coerce(float), vol.Range(min=0, max=120)
                ),
                vol.Optional("timer_restarts_on_repeat"): cv.boolean,
                vol.Optional("assumed_state"): cv.boolean,
            },
        ),
        "set_write_type": (
            set_write_type,
            {
                vol.Optional("write_type"): vol.In([w.value for w in WriteType]),
                vol.Optional("ch_write_type"): vol.In([w.value for w in WriteType]),
            },
        ),
        "set_device": (
            set_device,
            {vol.Optional("device"): cv.string, vol.Optional("initial_setpoint"): _SETPOINT},
        ),
        "set_boiler": (set_boiler, {vol.Required("profile"): vol.In(list(BOILERS))}),
        "set_lockout": (
            set_lockout,
            {
                vol.Required("seconds"): vol.All(vol.Coerce(float), vol.Range(min=0, max=3600)),
                vol.Optional("pump_stands"): cv.boolean,
            },
        ),
        "set_wall_setpoint": (
            set_wall_setpoint,
            {
                vol.Optional("temperature"): vol.All(vol.Coerce(float), vol.Range(min=5, max=30)),
                vol.Optional("hold"): cv.boolean,
            },
        ),
        "set_fault": (
            set_fault,
            {vol.Required("fault"): vol.In(FAULTS), vol.Optional("on"): cv.boolean},
        ),
        "draw_hot_water": (
            draw_hot_water,
            {
                vol.Required("minutes"): vol.All(vol.Coerce(float), vol.Range(min=0, max=120)),
                vol.Optional("litres_per_minute"): vol.All(
                    vol.Coerce(float), vol.Range(min=0, max=30)
                ),
            },
        ),
        "set_tank": (
            set_tank,
            {
                vol.Optional("temperature"): vol.All(vol.Coerce(float), vol.Range(min=5, max=90)),
                vol.Optional("setpoint"): vol.All(vol.Coerce(float), vol.Range(min=10, max=90)),
                vol.Optional("difference"): vol.All(vol.Coerce(float), vol.Range(min=1, max=20)),
            },
        ),
        "hold_dhw_charge": (hold_dhw_charge, {vol.Optional("held"): cv.boolean}),
        "freeze_dhw_setpoint": (
            freeze_dhw_setpoint,
            {
                vol.Optional("frozen"): cv.boolean,
                vol.Optional("after_writes"): vol.All(vol.Coerce(int), vol.Range(min=0, max=10)),
            },
        ),
        "ignition_faults": (
            ignition_faults,
            {
                vol.Optional("failed_starts"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
                vol.Optional("flame_losses"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
            },
        ),
        "reset_ignition_counters": (reset_ignition_counters, {}),
        "stick_mixing_valve": (stick_mixing_valve, {vol.Optional("stuck"): cv.boolean}),
        "ignore_mixing_target": (
            ignore_mixing_target,
            {vol.Optional("enabled"): cv.boolean, vol.Optional("read_back"): cv.boolean},
        ),
        "set_circuits": (set_circuits, {vol.Optional("circuits"): object}),
        "set_second_circuit": (
            set_second_circuit,
            {
                vol.Optional("present"): cv.boolean,
                vol.Optional("runs"): cv.boolean,
                vol.Optional("ignores_writes"): cv.boolean,
                vol.Optional("available"): cv.boolean,
            },
        ),
        "set_lowest_water": (
            set_lowest_water,
            {
                vol.Optional("temperature"): vol.Any(None, _LOWEST_WATER),
                vol.Optional("shown"): cv.boolean,
            },
        ),
    }
    for name, (handler, schema) in services.items():
        hass.services.async_register(DOMAIN, name, handler, vol.Schema(schema))
