"""Control options (flow-setpoint mode) as core objects, and what keeps control from starting.

No Home Assistant imports. Every value has a cautious default; a blocker is a translation key
naming what the user must provide or fix before control may be switched on. Nothing goes to the
boiler's persistent memory: a picked setpoint entity and an external-control switch must be
declared expiring or held, and a heating switch declared otherwise is left alone ("off" is then a
low setpoint). The hand-back value is bound by the highest water temperature, never clamped, and
"off" must not read as it (S-21, S-49); "off" sent as a low setpoint stays at least 1 K below the
lowest water temperature, or the boiler would not see a change (P-43). Provisional
decisions of phase F (K4, the review, closed on 2026-12-08 and left them standing,
`docs/en/development/plans/plan-0.2.md`):
control only for an installation with one circuit fed by the boiler flow (unmixed, or passive
fixed); the curve starts from a default slope by the rooms it serves, stored once (I14.12, the
owner's decision of 2026-11-30, ``with_default_slope``). VT's central boiler decides whether
the boiler heats (I12): its command switches a helper (an ``input_boolean``) the user picks here,
never the boiler; without the helper control does not start.

What the form refuses is a blocker too, for options that reach the plugin without it (a hand
edit, an older version's options — X5): one entity in two roles (P-03), one entity for two
signals (P-16), a topology that does not suit the path (P-44), a curve whose values do not fit
together (P-68), and — decision 11, which K4 (closed on 2026-12-08) left standing — control
without a heating switch the boiler does not store, where "off" would be a low setpoint (S-39).

Both gateway topologies ask what is wired to the gateway's thermostat terminals (decision 1,
S-01): an OpenTherm thermostat, an on/off contact, nothing, or "I don't know". The gateway keeps
a ``CH=0`` through ``CS=0`` and the override's lapse, so after a crash while "off" an on/off
contact could not heat the house: control is blocked for it, for "I don't know", and for no
answer — a gateway entry made before 0.2.2 keeps control stopped until the user answers, with a
notice asking for it (answer K). An answer that contradicts the topology blocks too.

An on/off boiler (class 3, X8) is switched through a relay: a switch, or a boiler thermostat
entity set to heat or off — never a helper, which confirms nothing. The relay's own settings are
the user's declaration, each unanswered one read cautiously (``core.relay``); without the tick
"this is a separate relay contact, not a setting stored in the boiler's memory" control does not
start (answer G). The water-temperature parts — curve, limits, ramp, comfort correction, the
circuit rules, the topology and the read-back — do not apply there; VT's decision does, and the
hand-back's effect is the relay's rest state. Water-temperature control needs flame and
flow mapped, which the entry itself no longer requires.
"""

from __future__ import annotations

import logging
import math
import re
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum
from types import MappingProxyType
from typing import Any

from .const import (
    BOILER,
    CONTROL,
    OPENTHERM_GW_DOMAIN,
    READ_BACK_SIGNALS,
    SIGNALS,
    has_control_section,
)
from .core.circuit_requests import OtherAutomation
from .core.controller import OUTAGE_LOST_S, ControlConfig, circuit_group
from .core.curve import (
    SHIFT_BOUNDS,
    SLOPE_BOUNDS,
    HeatingCurve,
    curve_of,
    default_slope,
    fit_slope_shift,
    outdoor_time_constant,
)
from .core.device_template import (
    BY_PLATFORM,
    BY_TOPIC,
    BY_UNIQUE_ID,
    ENTITY_READ_BACK,
    EVERY_SIGNAL,
    GATEWAY_FLAG,
    GATEWAY_RELEASE,
    GATEWAY_ZERO_RULE,
    NO_GATEWAY_SOURCE,
    NO_SUGGESTION,
    OFF_BY_SETPOINT,
    READ_BACK,
    RELAY_OFF,
    RELAY_REST,
    RELAY_STATE,
    REPEAT_WARNING_AFTER_S,
    SAME_DEVICE,
    SEPARATE_READ_BACK,
    SWITCH_OFF,
    TRANSPORT_PATHS,
    listen_fields,
    listen_pairs,
    suggested_keys,
    suggested_labels,
)
from .core.guards import HELD_REFRESH_S, GuardConfig, WriteType
from .core.hand_back import DEVICE_TIMEOUT_BOUNDS_S, DEVICE_TIMEOUT_DEFAULT_S
from .core.installation import (
    Boiler,
    BoilerClass,
    Circuit,
    CircuitControl,
    EmitterType,
    Installation,
    MixingDrive,
    MixingTarget,
    SecondDevice,
    Zone,
)
from .core.least_times import (
    PAUSE_DEFAULT_MIN,
    PAUSE_MAX_MIN,
    PAUSE_MIN_MIN,
    PauseConfig,
    pause_problem,
)
from .core.limits import LOWEST_WATER_CONDENSING, FlowLimits, LowestWaterRule, install_cap
from .core.loop import DEFAULT_OFF_SETPOINT, LoopConfig
from .core.mixing import MixingCircuit, excess_of
from .core.outdoor_cutoff import (
    BAND_DEFAULT_K,
    BAND_MAX_K,
    BAND_MIN_K,
    THRESHOLD_DEFAULT_C,
    THRESHOLD_MAX_C,
    THRESHOLD_MIN_C,
    CutoffConfig,
    cutoff_problem,
)
from .core.relay import (
    REPEAT_DEFAULT_S,
    REPEAT_MAX_S,
    REPEAT_MIN_S,
    TIMER_MAX_S,
    TIMER_MIN_S,
    RelayConfig,
    RelayPowerOn,
    RelayReports,
    RelayRest,
    RelayTimer,
)
from .core.reload_carry import CARRY_LAPSE_MAX_S
from .core.signals import Signal
from .core.valve_guard import (
    GAP_PCT,
    OPENING_DEFAULT_MIN,
    OPENING_MAX_MIN,
    OPENING_MIN_MIN,
    START_DEFAULT_PCT,
    START_MAX_PCT,
    START_MIN_PCT,
    STOP_DEFAULT_PCT,
    STOP_MIN_PCT,
    WAIT_DEFAULT_MIN,
    WAIT_MAX_MIN,
    WAIT_MIN_MIN,
    guard_problem,
)
from .core.valve_guard import GuardConfig as ValveGuardConfig
from .core.water import EXCESS_DEFAULT_K, Mixer, WaterChoice, WaterGroup

_LOGGER = logging.getLogger(__name__)

MINUTE = 60.0
KEEPALIVE_S = 30.0
# The OTGW's heating override CH= is held — the PIC keeps it in its RAM until CH=1 or a reset —
# yet it goes out again with every CS keep-alive: no memory wears, and a PIC reset nothing traces
# then loses "heating off" for one keep-alive at most, not X1's 5-minute held refresh
# (provisional, K4). Entity paths keep the 5-minute refresh.
OTGW_CH_REFRESH_S = KEEPALIVE_S

# Every control option's default, in the unit the options store: the parser and the options
# forms both read them here.
CONTROL_DEFAULTS: Mapping[str, Any] = MappingProxyType(
    {
        # The lowest water temperature (decision 2): a condensing boiler's default, 20 °C — the
        # default follows the boiler's technology (``core.limits.LowestWaterRule``, the owner's
        # decision of 2026-11-30): 40 °C low-temperature, none standard. An entry whose control
        # section had none keeps 25 °C, written by the entry migration.
        "hard_min": LOWEST_WATER_CONDENSING,
        "hard_max": 70.0,
        "ramp_k_per_min": 1.0,
        "decision_interval_min": 5.0,
        "off_setpoint": DEFAULT_OFF_SETPOINT,
        # Off (K4, the user's decision of 2026-11-17, reversing G11 B): with VT's TPI zones it
        # sat at its limit for little comfort and multiplied the starts (J4's F8), and the
        # literature's room influence is a proportional shift from a reference room without a
        # radiator valve. An entry keeps what it stored.
        "comfort_correction": False,
        # The correction's limit, the user's (G11 B): the only bound above the curve since the
        # "correction range" went (I8, decision B6).
        "comfort_correction_max_k": 3.0,
        # Without the tick, VT giving no answer at all means no heating and an alarm (answer F).
        "own_room_controller": False,
    }
)
# I22 (the owner's decision of 2026-12-08): the comfort correction cannot be switched on in this
# version — it does not work as it should, and an analysis will decide what becomes of it
# (`research/2026-12-08-prompt-comfort-correction-analysis.md`). Its code stays for that analysis
# and for a later re-enable, the owner's decision. While this is False the parsed control has it
# off whatever the options store (a stored limit is kept, never read), the forms ask neither it
# nor its limit, its button is not created, and the Boiler page, the AI assistants' tools and the
# diagnostics tell it as not offered. Read through ``comfort_correction_offered()`` only, so a
# test can switch it on in one place.
COMFORT_CORRECTION_OFFERED = False
# The comfort correction's two control options: its tick and its limit.
COMFORT_CORRECTION_KEYS = ("comfort_correction", "comfort_correction_max_k")


def comfort_correction_offered() -> bool:
    """Whether the comfort correction can be switched on in this version (I22: not)."""
    return COMFORT_CORRECTION_OFFERED


# I14.11: the curve as boiler makers set it — a slope, the user's to enter (no default), and a
# shift, none by default.
CURVE_DEFAULTS: Mapping[str, float] = MappingProxyType({"shift": 0.0})
# W55: the setpoint's fall after a circuit that needed warmer water, K a minute. No default: empty,
# it is the ramp's rate, and it is read only where ``water_fall_applies``.
FALL_RATE = "fall_k_per_min"
# The options form's bounds of every control number it takes, in the unit the options store; the
# form reads them here. A stored one not finite or outside them — a hand edit, an import — is
# refused, so control is left out: never run on a value the form would not take (PB-24).
CONTROL_BOUNDS: Mapping[str, tuple[float, float]] = MappingProxyType(
    {
        # Up to 75 °C (50 °C until 2026-11-30): a standard boiler's manual may ask for 55–70 °C
        # (ASHRAE Guideline 36: 68 °C); Vaillant's maximum flow defaults to 75 °C.
        "hard_min": (10.0, 75.0),
        "hard_max": (30.0, 90.0),
        "comfort_correction_max_k": (0.5, 10.0),
        "ramp_k_per_min": (0.1, 10.0),
        FALL_RATE: (0.1, 10.0),
        "decision_interval_min": (1.0, 30.0),
        "off_setpoint": (0.0, 30.0),
        "hand_back_value": (0.0, 90.0),
    }
)
CURVE_BOUNDS: Mapping[str, tuple[float, float]] = MappingProxyType(
    {"slope": SLOPE_BOUNDS, "shift": SHIFT_BOUNDS}
)
# W33 (the owner's decisions of 2026-12-18, R1): the outdoor cut-off — central heating held off
# above an outdoor temperature — in the control section: its switch, its threshold (°C) and its
# band (K). On by default at 20 °C with 1 K, for new entries and, at the upgrade, existing ones:
# a named exception to the opt-in of principle 11 (``plan-w33-outdoor-cutoff.md``, "What this
# reverses"). The default lives here only: in ``core`` the cut-off is off unless given. Not an
# advanced key ("restore defaults" never resets it), and not an answer a hand-back is judged by.
# A stored value that cannot be used never leaves control out (W33-D13): the cut-off is off,
# control runs, and a repair issue names it (``parse_outdoor_cutoff``).
OUTDOOR_CUTOFF = "outdoor_cutoff"
OUTDOOR_CUTOFF_TEMPERATURE = "outdoor_cutoff_temperature"
OUTDOOR_CUTOFF_BAND = "outdoor_cutoff_band"
CUTOFF_KEYS = (OUTDOOR_CUTOFF, OUTDOOR_CUTOFF_TEMPERATURE, OUTDOOR_CUTOFF_BAND)
CUTOFF_DEFAULTS: Mapping[str, Any] = MappingProxyType(
    {
        OUTDOOR_CUTOFF: True,
        OUTDOOR_CUTOFF_TEMPERATURE: THRESHOLD_DEFAULT_C,
        OUTDOOR_CUTOFF_BAND: BAND_DEFAULT_K,
    }
)
# The form's bounds, from ``core.outdoor_cutoff`` (their sources there); the floor of the point
# where heating returns is ``cutoff_problem``'s, shared by the form and the parser.
CUTOFF_BOUNDS: Mapping[str, tuple[float, float]] = MappingProxyType(
    {
        OUTDOOR_CUTOFF_TEMPERATURE: (THRESHOLD_MIN_C, THRESHOLD_MAX_C),
        OUTDOOR_CUTOFF_BAND: (BAND_MIN_K, BAND_MAX_K),
    }
)
# Why a stored cut-off cannot be used, beside ``CutoffProblem``'s threshold, band and floor: a
# switch that is no yes or no.
CUTOFF_SWITCH_PROBLEM = "switch"
# W61 (the owner's yes of 2027-01-01, R3, R9): the guard of open valves — heating starts only
# once the rooms' valves are open enough together — in the control section: its switch, the sum a
# start needs (X, %), the sum heating stops below (Y, %), the opening time of a relay's actuator
# (T, min) and the wait before the stop (W, min). Off by default, so no migration and no notice.
# The numbers' defaults and bounds are ``core.valve_guard``'s; W's start value is 10 minutes where
# a room has a relay and is set by the form when the guard is first switched on. A stored value
# that cannot be used never leaves control out: the guard is off, control runs, and a repair issue
# names it (``parse_valve_guard``).
VALVE_GUARD = "valve_guard"
VALVE_GUARD_START = "valve_guard_start"
VALVE_GUARD_STOP = "valve_guard_stop"
VALVE_GUARD_OPENING_MIN = "valve_guard_opening_min"
VALVE_GUARD_WAIT_MIN = "valve_guard_wait_min"
GUARD_KEYS = (
    VALVE_GUARD,
    VALVE_GUARD_START,
    VALVE_GUARD_STOP,
    VALVE_GUARD_OPENING_MIN,
    VALVE_GUARD_WAIT_MIN,
)
GUARD_DEFAULTS: Mapping[str, Any] = MappingProxyType(
    {
        VALVE_GUARD: False,
        VALVE_GUARD_START: START_DEFAULT_PCT,
        VALVE_GUARD_STOP: STOP_DEFAULT_PCT,
        VALVE_GUARD_OPENING_MIN: OPENING_DEFAULT_MIN,
        VALVE_GUARD_WAIT_MIN: WAIT_DEFAULT_MIN,
    }
)
# The form's bounds; Y's top is X's top less the gap, and the gap to the X chosen is
# ``guard_problem``'s, shared by the form and the parser.
GUARD_BOUNDS: Mapping[str, tuple[float, float]] = MappingProxyType(
    {
        VALVE_GUARD_START: (START_MIN_PCT, START_MAX_PCT),
        VALVE_GUARD_STOP: (STOP_MIN_PCT, START_MAX_PCT - GAP_PCT),
        VALVE_GUARD_OPENING_MIN: (float(OPENING_MIN_MIN), float(OPENING_MAX_MIN)),
        VALVE_GUARD_WAIT_MIN: (float(WAIT_MIN_MIN), float(WAIT_MAX_MIN)),
    }
)
# Why a stored guard cannot be used, beside ``GuardProblem``'s numbers: a switch that is no yes or
# no.
GUARD_SWITCH_PROBLEM = "switch"
# W66 (the owner's yes of 2027-01-01): the rooms too small to heat alone — a list of their
# thermostats, none at first. W67: the rooms that keep the limits near freezing, none at first:
# every other one may lift them there. Apart from ``GUARD_KEYS``: a bad value here never puts the
# guard out of use (S5, F7), and no repair issue names it.
VALVE_GUARD_SMALL_ROOMS = "valve_guard_small_rooms"
VALVE_GUARD_FROST_KEPT = "valve_guard_frost_kept"
ROOM_LISTS = (VALVE_GUARD_SMALL_ROOMS, VALVE_GUARD_FROST_KEPT)
# An entity ID as Home Assistant accepts it (``homeassistant.core.valid_entity_id``): small
# letters, digits and "_", in either part no "_" first or last, nor two together.
_ENTITY_ID = re.compile(r"[a-z0-9]+(?:_[a-z0-9]+)*\.[a-z0-9]+(?:_[a-z0-9]+)*")
# W4 (the owner's yes of 2027-01-01, R15, R16): the least pause after heating — after the plugin
# turns heating off, nothing starts for this many minutes — in the control section, beside the
# guard: its switch and its length. Off by default, so no migration and no notice. The bounds and
# the start value are ``core.least_times``'; a stored value that cannot be used never leaves
# control out: the pause is off, control runs, and a repair issue names it
# (``parse_least_pause``).
LEAST_PAUSE = "least_pause"
LEAST_PAUSE_MIN = "least_pause_min"
PAUSE_DEFAULTS: Mapping[str, Any] = MappingProxyType(
    {LEAST_PAUSE: False, LEAST_PAUSE_MIN: PAUSE_DEFAULT_MIN}
)
PAUSE_BOUNDS: tuple[float, float] = (float(PAUSE_MIN_MIN), float(PAUSE_MAX_MIN))
# W9 (the owner's yes of 2027-01-01, R32): keep the last valves open until the boiler's pump stops —
# the plugin then closes them itself (``core.valve_hold``) — in the control section, beside the
# guard. Off by default: only a stored yes switches it on, anything else is off. It does nothing
# unless the running VT lets a valve be held (``vtherm_link.vt_holds_valves``).
HOLD_LAST_VALVES = "hold_last_valves"
# The design outdoor temperature's bounds an earlier version's entry migration read (minor
# version 6); nothing asks it since I14.11.
DESIGN_OUTDOOR_BOUNDS = (-45.0, 10.0)
# The lowest water temperature written by the entry migration (minor version 3) into a control
# section stored without one: 0.2.1's default, so no installation's floor drops silently
# (provisional, K4).
MIGRATED_HARD_MIN = 25.0
# The owner's decision of 2026-11-30: the technology the lowest water temperature was entered for
# (``BoilerTechnology``'s value), written with it by the "Heating curve" item. A low-temperature
# or standard boiler runs only on a value entered for it (``LowestWaterRule.confirmed``).
HARD_MIN_FOR = "hard_min_for"
# I12 (the user's decision of 2026-11-25): the helper VT's central boiler switches — VT's decision
# whether the boiler heats. An ``input_boolean`` the user creates; none by default.
VT_HELPER = "vt_boiler_helper"
VT_HELPER_DOMAIN = "input_boolean"
# I14.12 (N30): VT's central boiler's two thresholds — the count of active heating devices and
# their total power that start the boiler — as VT's own ``number`` entities the user picks under
# "Link with Versatile Thermostat"; read for the Boiler page and the analyses, never for control.
VT_DEVICE_THRESHOLD = "vt_device_threshold_entity"
VT_POWER_THRESHOLD = "vt_power_threshold_entity"
VT_THRESHOLD_KEYS = (VT_DEVICE_THRESHOLD, VT_POWER_THRESHOLD)
# The plugin's own demand settings, gone with I12 (minor version 22): VT's central boiler has its
# own thresholds and activation delay.
VT_SETTINGS_MOVED = (
    "count_threshold",
    "count_by",
    "power_threshold_kw",
    "opening_threshold",
    "activation_delay_s",
)
# I12.9 (minor version 23, the user's decision of 2026-11-25): the plugin pauses no zone's
# learning any more; the setting goes from the control section.
LEARNING_PAUSES_REMOVED = "learning_pauses"
# I12.10 (minor version 24, the user's decision of 2026-11-25): the plugin's own frost protection
# goes — VT's frost preset and central mode do it — and its settings with it.
FROST_REMOVED = ("frost_limit", "frost_release", "frost_zone")
# I13.7, removed in I14.3: the modulation cap's tick and value went (minor version 26). On the
# entity path the migration kept the cap's number entity (``modulation_cap_entity``) to release a
# cap an earlier version may have left; W18 removed that release, and the key stays in the stored
# options, read by nothing (W18-D1 a).
MODULATION_CAP_REMOVED = ("modulation_cap", "modulation_cap_pct")
# Minor version 36 (the owner, 2026-12-25): control no longer returns by itself after another
# controller — the user restores it in the repair issue —, and both its options go.
RETURN_REMOVED = ("return_after_outside_change", "return_after_switch_hand_back")


class WritePath(StrEnum):
    ENTITY = "entity"  # a writable entity the user picked
    OPENTHERM_GW = "opentherm_gw"  # built-in OTGW through Home Assistant's opentherm_gw
    OTGW_MQTT = "otgw_mqtt"  # built-in OTGW through its firmware's MQTT commands
    RELAY = "relay"  # an on/off boiler's relay: heating on and off only (class 3, X8)


class Connection(StrEnum):
    """How the boiler is connected — the setup's first question (I6, decision 1) — where the
    code names the route itself (T10). Every route is a device file's (``device_templates/``):
    an entry stores its id, and what it can do comes from its checked file. The code names only
    these, each for what it does with it: an entry stored before the question is read by its
    write path (the two gateways, another writable entity, the relay); the code's own readings
    stand in where no checked file gives the route (the two gateways, ESPHome, EMS-ESP,
    ``CONNECTION_READINGS``); the relay has forms of its own, and read only asks nothing for
    control. Every other route — a new device's — is known by its file alone, and the boiler
    module's by its file and as another name (``ROUTE_ALIASES``, T11). The form offers these in
    this order, each monitoring only while no checked file gives it, and every other route its
    checked file gives before the last two, except another name."""

    OPENTHERM_GW = "opentherm_gw"  # Home Assistant's OpenTherm Gateway integration
    OTGW_MQTT = "otgw_mqtt"  # the OTGW firmware over MQTT
    ESPHOME = "esphome"  # ESPHome OpenTherm
    EMS_ESP = "ems_esp"
    RELAY = "relay"  # an on/off boiler's relay
    OTHER_ENTITY = "other_entity"  # another writable entity (advanced)
    READ_ONLY = "read_only"  # another integration, read only


# The catch-alls, last in the form: another writable entity, and read only.
_LAST_OFFERED = (Connection.OTHER_ENTITY, Connection.READ_ONLY)
# T11 of the device templates (the owner's decision at stop S2, 2026-12-05): a route the form no
# longer offers, kept as another name for one it does. The boiler module's route and another
# writable entity differed only in the class's default, so the form offers the second alone. An
# entry that stored the first keeps it: its own checked file still gives what it can do — the
# class by mode among it —, so it runs as before; the first panel shows it as the route it names.
ROUTE_ALIASES: Mapping[str, Connection] = MappingProxyType(
    {"boiler_module": Connection.OTHER_ENTITY}
)


class ControlMode(StrEnum):
    """What the user wants the plugin to do (I6, decision 6); chosen on purpose, no default."""

    FULL = "full"  # the curve: the plugin sets the water temperature
    ON_OFF = "on_off"  # the relay: heating on and off
    MONITOR = "monitor"  # monitoring only
    # "Room temperature only" left the panel until it works (I8, decision C2): the 0.3
    # thermostat-like mode; an entry with it reads as monitoring only (minor version 14).


ROOM_VALUES_FROM_BEFORE = "room_values"
# The modes that keep control off, each its own reason (decision 6).
NO_CONTROL_MODES = frozenset({ControlMode.MONITOR})


def connection_suggested_by(path: object) -> Connection | None:
    """The connection a stored write path names, for an entry made before the question
    (decision 12); an entity may be ESPHome, EMS-ESP or another device, so none is guessed."""
    return {
        WritePath.OPENTHERM_GW.value: Connection.OPENTHERM_GW,
        WritePath.OTGW_MQTT.value: Connection.OTGW_MQTT,
        WritePath.RELAY.value: Connection.RELAY,
    }.get(path if isinstance(path, str) else "")


class Topology(StrEnum):
    GATEWAY_STANDALONE = "gateway_standalone"  # the gateway is master: hand-back stops heating
    GATEWAY_WITH_THERMOSTAT = "gateway_with_thermostat"  # hand-back: the thermostat takes over
    VIRTUAL = "virtual"  # a controller on the HA side (e.g. an ESPHome OpenTherm master)


# A gateway that only listens is monitoring only, a control mode (I8, decision B7): the stored
# topology reads so (minor version 16).
MONITOR_MODE_FROM_BEFORE = "monitor_mode"


# T4 of the device templates (``docs/en/development/plans/plan-t-device-templates-2.md``): what a
# connection can do — its control modes, its boiler class, its topologies and its write path —
# comes from its device file, checked when the run reads the files (``device_template_loader``).
# The class word ``by_mode``: the boiler's own module monitors by default and counts as able to
# set the water only where full control is chosen on purpose (decision 5).
BY_MODE = "by_mode"
ENTITY_TRANSPORT = "entity"  # the transport of the writable entity's form


@dataclass(frozen=True, slots=True)
class Suggestions:
    """How the signals' panels find the connection's own entities to suggest (``suggest``, T5):
    the finder (``by``) and its tables. By unique ID: each field's entity domain and the key that
    ends its unique ID. By MQTT topic: the prefix the device reports under, its setup fields as
    ``{field}``, and each field's topic under it — the one list the device's reports are
    listened to on —, with the domains suggested for a field only where no entity of another
    domain reads its topic. The default suggests nothing."""

    by: str = NO_SUGGESTION
    keys: tuple[tuple[str, tuple[str, str]], ...] = ()  # field, (domain, unique-ID key)
    prefix: str = ""
    labels: tuple[tuple[str, str], ...] = ()  # field, its topic under the prefix
    last_domains: tuple[tuple[str, tuple[str, ...]], ...] = ()  # field, domains


@dataclass(frozen=True, slots=True)
class ConnectionForm:
    """What the setup and options forms take from a connection's checked device file (T5): the
    interface form's own fields (``setup_fields``: the gateway, the MQTT topics); on the
    writable entity's form, the write types it starts from (``write_type``, ``ch_write_type``)
    and those it does not ask (``fixed``: the device fixes them), the hand-back method it
    starts from and the device's timeout for the timeout method; the ticks the user must
    confirm before control (decision 3); the translation key of the signals step's hint; how
    the signals' panels suggest the device's own entities; the device's known limits, which the
    Heating panel lists under the hint (the owner's choice of 2026-12-05). The write types and
    the hand-back are the writable entity's form's: a connection that writes another way leaves
    them unknown. The defaults: nothing known — the user declares it."""

    setup_fields: tuple[str, ...] = ()
    write_type: WriteType = WriteType.UNKNOWN
    ch_write_type: WriteType = WriteType.UNKNOWN
    fixed: tuple[str, ...] = ()  # of "write_type", "ch_write_type"
    hand_back: HandBack | None = None
    hand_back_timeout_s: float | None = None
    must_confirm: tuple[str, ...] = ()
    hint: str | None = None
    suggest: Suggestions = Suggestions()
    known_limits: tuple[str, ...] = ()  # names; each a text under ``device_template.LIMIT_TEXTS``


@dataclass(frozen=True, slots=True)
class ConnectionSafety:
    """The safety layer control runs with (T6), as the device's checked file gives it — the
    rules in ``core.device_template`` tie each mechanism to the writer that has it, so a file
    only chooses among the code's: how heating stops (``off_method``: a heating switch, a
    gateway's flag, a low setpoint, the relay) and, as a setpoint, its value and the time within
    which the device falls back by itself; the lowest setpoint the device takes as a lapsing
    one, and whether 0 releases its override; how the boiler is handed back where the device
    fixes it (a gateway's release, the relay's rest state; on an entity the user picks it, the
    form starting from the file's) and what confirms it. The water limits, the guards and the
    gateway writers' own floor stay in the code. Nothing known by default."""

    off_method: str | None = None
    off_setpoint_c: float | None = None
    falls_back_s: float | None = None
    min_c: float | None = None
    zero_releases: bool = False
    hand_back: str | None = None
    confirmed_by: str | None = None

    @property
    def own_off_setpoint(self) -> float | None:
        """The value "off" is where the device's own low setpoint stops heating — it falls back
        by itself within a known time (the check: and its setpoint lapses); ``None`` elsewhere."""
        if self.off_method != OFF_BY_SETPOINT or self.falls_back_s is None:
            return None
        return self.off_setpoint_c


# The write paths' own mechanisms — what each one's writer does (T6). Control runs with them
# where no checked file gives the stored write path: an entry stored before the connection
# question, a connection no checked file gives — it monitors only, and a hand-back owed still
# goes out, and is judged, through the path the boiler was taken with —, or a path left from
# another connection. The gateways' lowest lapsing setpoint is their writers' own floor
# (``transport.writers.OTGW_MIN_SETPOINT``); on an entity the hand-back is the user's.
_GATEWAY_SAFETY = ConnectionSafety(
    off_method=GATEWAY_FLAG,
    zero_releases=True,
    hand_back=GATEWAY_RELEASE,
    confirmed_by=SEPARATE_READ_BACK,
)
PATH_SAFETY: Mapping[WritePath, ConnectionSafety] = MappingProxyType(
    {
        WritePath.OPENTHERM_GW: _GATEWAY_SAFETY,
        WritePath.OTGW_MQTT: _GATEWAY_SAFETY,
        WritePath.ENTITY: ConnectionSafety(off_method=SWITCH_OFF, confirmed_by=ENTITY_READ_BACK),
        WritePath.RELAY: ConnectionSafety(
            off_method=RELAY_OFF, hand_back=RELAY_REST, confirmed_by=RELAY_STATE
        ),
    }
)


@dataclass(frozen=True, slots=True)
class ConnectionWriting:
    """How a route's writer writes (T7), as the device's checked file gives it — the rules in
    ``core.device_template`` keep it to what the code's writers can do. A gateway's service
    domain and its two command names; or its MQTT command topic, with the setup fields and
    ``{command}``, its two command names and how a payload is written (the setpoint's decimals,
    heating's on and off). Whether a write counts as failed while the gateway's read-back is
    unavailable (``reachable_by: read_back``). And how often each value goes out again: the
    setpoint's and heating's write types as the file gives them, each with its repeat — an
    expiring value's keep-alive, a held one's refresh —, used only where control writes the
    value as that type. The writers, the data their calls carry, the release's steps and its
    ``0`` stay in the code. Nothing known by default."""

    domain: str | None = None
    setpoint_command: str | None = None
    ch_command: str | None = None
    command_topic: str | None = None
    setpoint_decimals: int | None = None
    ch_on: str | None = None
    ch_off: str | None = None
    reachable_by_read_back: bool = False
    write_type: WriteType = WriteType.UNKNOWN
    repeat_s: float | None = None
    ch_write_type: WriteType = WriteType.UNKNOWN
    ch_repeat_s: float | None = None
    # I23.5: within how long the device lets go of the setpoint by itself, as the file declares
    # it (``setpoint.expires_after_s``); ``None`` where it declares none.
    expires_after_s: float | None = None


# The OTGW's ``CS`` lapses unless repeated at least every minute (its firmware page: "a vigilance
# check to prevent runaway heating"): the gateway paths' own lapse where no checked file gives it
# (I23.5).
OTGW_LAPSE_S = MINUTE

# The write paths' own writing (T7), as each one's writer wrote before the device files: control
# writes with it where no checked file gives the stored write path, as with ``PATH_SAFETY`` — a
# hand-back owed goes out through the commands the boiler was taken with. The gateways: ``CS``
# lapses unless repeated within a minute, the PIC keeps ``CH=`` until ``CH=1`` or a reset — held,
# not stored, so the heating switch stays in use (X6) —, sent again with every ``CS`` keep-alive
# (``OTGW_CH_REFRESH_S``). On an entity the user declares the write types; on the relay none.
_GATEWAY_REPEATS = ConnectionWriting(
    reachable_by_read_back=True,
    write_type=WriteType.EXPIRING,
    repeat_s=KEEPALIVE_S,
    ch_write_type=WriteType.HELD,
    ch_repeat_s=OTGW_CH_REFRESH_S,
    expires_after_s=OTGW_LAPSE_S,
)
PATH_WRITING: Mapping[WritePath, ConnectionWriting] = MappingProxyType(
    {
        WritePath.OPENTHERM_GW: replace(
            _GATEWAY_REPEATS,
            domain=OPENTHERM_GW_DOMAIN,
            setpoint_command="set_control_setpoint",
            ch_command="set_central_heating_ovrd",
        ),
        WritePath.OTGW_MQTT: replace(
            _GATEWAY_REPEATS,
            command_topic="{mqtt_top}/set/{mqtt_node}/{command}",
            setpoint_command="ctrlsetpt",
            ch_command="chenable",
            setpoint_decimals=1,
            ch_on="1",
            ch_off="0",
        ),
        WritePath.ENTITY: ConnectionWriting(),
        WritePath.RELAY: ConnectionWriting(),
    }
)


@dataclass(frozen=True, slots=True)
class ConnectionReadings:
    """How a connection's readings are taken (T8), as the device's checked file gives it — the
    rules in ``core.device_template`` keep it to the code's readers. The topics heard for report
    times (``transport.mqtt_reports``): under ``listen_prefix``, its setup fields as ``{field}``,
    each signal's own topic, or ``"*"`` with a JSON topic whose message carries many signals
    (``listen``, in the file's order) — each signal there by its field (``fields``, I19.4; none,
    none heard there). How the gateway's own entities are told
    (``gateway_source``): the OpenTherm Gateway integration's by their platform — which the code
    counts as the gateway's on every connection —, or the OTGW firmware's MQTT entities by the
    Home Assistant device of the setpoint read-back. Whether those read 0 as unknown, with the
    gateway's outdoor rule (``zero_rule``), and whether their fault flags count only with the
    boiler's fault indication on (``fault_gate``). The "never repeats" warning: the platform
    whose sensors it names, and after how long. The readers — how a topic is heard, which
    entities a source finds, the zero and outdoor rules, the gate, the warning's check — stay in
    the code. Nothing by default."""

    listen_prefix: str | None = None
    listen: tuple[tuple[str, str], ...] = ()  # (a signal, or "*"; its topic under the prefix)
    gateway_source: str = NO_GATEWAY_SOURCE
    zero_rule: bool = False
    fault_gate: bool = False
    repeat_platform: str | None = None
    repeat_after_s: float | None = None
    fields: tuple[tuple[str, str], ...] = ()  # (a signal, its field on the JSON topics)

    @property
    def told_by_device(self) -> bool:
        """The gateway's MQTT entities are told by the read-back's Home Assistant device."""
        return self.gateway_source == SAME_DEVICE

    @property
    def message_fields(self) -> dict[str, str] | None:
        """Each signal's field in a message on the JSON topics (I19.4); ``None`` where each
        topic carries one value — a route with JSON topics listens on no other kind."""
        return dict(self.fields) if any(key == EVERY_SIGNAL for key, _t in self.listen) else None


# The code's own readings (T8), as it took them before the device files: the readings stand in
# with them where no checked file gives the connection, so a file that fails leaves the monitor's
# freshness and alarms as they were. The OTGW firmware's topic, under ``<top>/value/<node>/``, for
# each boiler signal it publishes: an OpenTherm ID's label (``OTGW-Core.h``), or a status bit of ID
# 0 (``OTGW-Core.ino``) — the one list its file's ``readings.listen`` gives too (decision 4 of
# 2026-11-30). EMS-ESP's boiler data, in its nested format and in its single-topic one.
OTGW_TOPICS: Mapping[Signal, str] = MappingProxyType(
    {
        Signal.FLAME: "flame",  # the boiler's status bit
        Signal.FLOW: "Tboiler",  # ID 25
        Signal.RETURN: "Tret",  # ID 28
        Signal.MODULATION: "RelModLevel",  # ID 17
        Signal.PRESSURE: "CHPressure",  # ID 18
        Signal.DHW_ACTIVE: "domestichotwater",  # the boiler's status bit
        Signal.CH_ACTIVE: "centralheating",  # the boiler's status bit
        Signal.FAULT_INDICATION: "fault",  # the boiler's status bit
        Signal.OUTDOOR: "Toutside",  # ID 27
        Signal.FLUE_GAS: "Texhaust",  # ID 33
        Signal.CH_SETPOINT: "TSet",  # ID 1: the setpoint the boiler is sent
        # I14.14: the boiler's own counts (IDs 113 and 114).
        Signal.FAILED_IGNITIONS: "BurnerUnsuccessfulStarts",
        Signal.FLAME_LOSSES: "FlameSignalTooLow",
        # I14.20: hot water — its temperature (ID 26), its setpoint (ID 56), and hot water
        # enabled as the master (the thermostat or the gateway) sends it: its status bit of ID 0.
        Signal.DHW_TEMPERATURE: "Tdhw",
        Signal.DHW_SETPOINT: "TdhwSet",
        Signal.DHW_ENABLED: "dhw_enable",
    }
)
EMS_ESP_TOPICS = ("boiler_data", "boiler_data_dhw")
# I19.4: a message of EMS-ESP's boiler data reports a signal only where it holds the signal's
# field, the one list its file's ``readings.fields`` gives too: the short name EMS-ESP gives the
# boiler's own value (``locale_translations.h``), which it publishes at the top of its boiler
# data (``boiler.cpp``: ``TAG_DEVICE_DATA``; its "tips and tricks": ``value_json.curflowtemp``
# on ``boiler_data``). Its hot water's values sit nested under ``dhw``, whose place in the
# single-topic format no document in ``research/`` gives: none of them has a field, so their
# ages are Home Assistant's own.
EMS_ESP_FIELDS: Mapping[Signal, str] = MappingProxyType(
    {
        Signal.FLAME: "burngas",  # "gas": the burner's flame
        Signal.FLOW: "curflowtemp",  # "current flow temperature"
        Signal.RETURN: "rettemp",  # "return temperature"
        Signal.MODULATION: "curburnpow",  # "burner current power", in %
        Signal.PRESSURE: "syspress",  # "system pressure"
        Signal.OUTDOOR: "outdoortemp",  # "outside temperature"
        Signal.FLUE_GAS: "exhausttemp",  # "exhaust temperature"
        Signal.CH_ACTIVE: "heatingactive",  # "heating active"
        Signal.DHW_ACTIVE: "tapwateractive",  # "tapwater active"
        Signal.PUMP_RUNNING: "heatingpump",  # "heating pump", on or off
    }
)
_GATEWAY_RULES = ConnectionReadings(zero_rule=True, fault_gate=True)
_TOLD_BY_DEVICE = replace(_GATEWAY_RULES, gateway_source=SAME_DEVICE)
CONNECTION_READINGS: Mapping[str, ConnectionReadings] = MappingProxyType(
    {
        Connection.OPENTHERM_GW: replace(_GATEWAY_RULES, gateway_source=BY_PLATFORM),
        Connection.OTGW_MQTT: replace(
            _TOLD_BY_DEVICE,
            listen_prefix="{mqtt_top}/value/{mqtt_node}",
            listen=tuple((signal.value, topic) for signal, topic in OTGW_TOPICS.items()),
        ),
        Connection.EMS_ESP: ConnectionReadings(
            listen_prefix="{ems_esp_base}",
            listen=tuple((EVERY_SIGNAL, topic) for topic in EMS_ESP_TOPICS),
            fields=tuple((signal.value, name) for signal, name in EMS_ESP_FIELDS.items()),
        ),
        Connection.ESPHOME: ConnectionReadings(
            repeat_platform="esphome", repeat_after_s=REPEAT_WARNING_AFTER_S["esphome"]
        ),
    }
)
# The write paths' own way of telling the gateway's entities (T8), as before the files: the OTGW
# firmware's MQTT path tells them by the read-back's device whatever connection is stored — an
# entry stored before the connection question, or a path left from another connection. The
# OpenTherm Gateway integration's entities count by their platform on every connection
# (``transport.entities.gateway_signals``): no path needs that.
PATH_READINGS: Mapping[WritePath, ConnectionReadings] = MappingProxyType(
    {WritePath.OTGW_MQTT: _TOLD_BY_DEVICE}
)


@dataclass(frozen=True, slots=True)
class ConnectionAbilities:
    """What a connection can do, as its checked device file gives it (T4): the modes offered
    (decision 6: monitoring always), the boiler class (decision 2: what the connection can do,
    not what the user wants now), the write path (decision 2) and the topologies the form
    offers and the check accepts — none for the relay (X8), the virtual one alone for a
    controller on Home Assistant's side. And what the forms take from the file (T5), the
    safety layer control runs with (T6), how its writer writes (T7), and how its readings are
    taken (T8)."""

    modes: tuple[ControlMode, ...]
    boiler_class: str  # a ``BoilerClass`` value, or ``BY_MODE``
    write_path: WritePath | None
    topologies: frozenset[Topology]
    form: ConnectionForm = ConnectionForm()
    safety: ConnectionSafety = ConnectionSafety()
    writing: ConnectionWriting = ConnectionWriting()
    readings: ConnectionReadings = ConnectionReadings()

    def class_for(self, mode: ControlMode) -> BoilerClass:
        if self.boiler_class == BY_MODE:
            return BoilerClass.FLOW_SETPOINT if mode is ControlMode.FULL else BoilerClass.READ_ONLY
        return BoilerClass(self.boiler_class)


def abilities_from_file(
    behaviour: Mapping[str, Any], route: Mapping[str, Any]
) -> ConnectionAbilities:
    """A route's abilities, from its checked device file (``core.device_template``): the route's
    modes, class and transport — its write path —, the device's topologies; its forms, its
    safety layer, its writing and its readings."""
    path = TRANSPORT_PATHS[str(route["transport"]["type"])]
    return ConnectionAbilities(
        modes=tuple(ControlMode(mode) for mode in route["control_modes"]),
        boiler_class=str(route["boiler_class"]),
        write_path=None if path is None else WritePath(path),
        topologies=frozenset(Topology(t) for t in behaviour.get("topologies", ())),
        form=form_from_file(behaviour, route),
        safety=safety_from_file(behaviour),
        writing=writing_from_file(behaviour, route),
        readings=readings_from_file(behaviour, route),
    )


def readings_from_file(
    behaviour: Mapping[str, Any], route: Mapping[str, Any]
) -> ConnectionReadings:
    """How a route's readings are taken, from its checked device file (T8): the route's topics
    heard and each signal's field on its JSON topics (I19.4), its gateway source, zero rule and
    "never repeats" warning; the device's fault gate."""
    readings = route.get("readings") or {}
    warning = readings.get("repeat_warning") or {}
    return ConnectionReadings(
        listen_prefix=_text(readings.get("listen_prefix")),
        listen=listen_pairs(readings.get("listen")),
        gateway_source=str(route.get("gateway_source", NO_GATEWAY_SOURCE)),
        zero_rule=readings.get("zero_rule") == GATEWAY_ZERO_RULE,
        fault_gate=(behaviour.get("fault_details") or {}).get("needs_indication") is True,
        repeat_platform=_text(warning.get("platform")),
        repeat_after_s=_given(warning.get("after_s")),
        fields=tuple(listen_fields(readings.get("fields")).items()),
    )


def readings_for(connection: str | None, path: object) -> ConnectionReadings:
    """How the readings are taken for an entry (T8): as the connection's checked device file
    says, whatever write path is stored — the readings are the connection's, as before the
    files; where no checked file gives the connection, as the code took them before the files
    (``CONNECTION_READINGS``), so a file that fails leaves the monitor's freshness and alarms as
    they were; nothing without a connection. A stored write path that tells the gateway's
    entities its own way adds it (``PATH_READINGS``): an entry stored before the connection
    question, or a path left from another connection."""
    abilities = None if connection is None else connection_abilities(connection)
    if abilities is not None:
        found = abilities.readings
    elif connection is not None:
        found = CONNECTION_READINGS.get(connection, ConnectionReadings())
    else:
        found = ConnectionReadings()
    write_path = _stored_path(path)
    own = None if write_path is None else PATH_READINGS.get(write_path)
    if own is not None and found.gateway_source != own.gateway_source:
        found = replace(
            found,
            gateway_source=own.gateway_source,
            zero_rule=own.zero_rule,
            fault_gate=own.fault_gate,
        )
    return found


def _given(value: Any) -> float | None:
    return None if value is None else float(value)


def _text(value: Any) -> str | None:
    return None if value is None else str(value)


def writing_from_file(behaviour: Mapping[str, Any], route: Mapping[str, Any]) -> ConnectionWriting:
    """How a route's writer writes, from its checked device file (T7): the route's commands,
    command topic, payloads and ``reachable_by``; the device's setpoint and heating, each its
    write type and repeat; the setpoint's own lapse (I23.5)."""
    transport = route["transport"]
    payloads = transport.get("payloads") or {}
    setpoint = behaviour.get("setpoint") or {}
    ch = behaviour.get("ch") or {}
    decimals = payloads.get("setpoint_decimals")
    return ConnectionWriting(
        domain=_text(transport.get("domain")),
        setpoint_command=_text(transport.get("setpoint_command")),
        ch_command=_text(transport.get("ch_command")),
        command_topic=_text(transport.get("command_topic")),
        setpoint_decimals=None if decimals is None else int(decimals),
        ch_on=_text(payloads.get("ch_on")),
        ch_off=_text(payloads.get("ch_off")),
        reachable_by_read_back=transport.get("reachable_by") == READ_BACK,
        write_type=WriteType(setpoint.get("write_type", WriteType.UNKNOWN)),
        repeat_s=_given(setpoint.get("repeat_every_s")),
        ch_write_type=WriteType(ch.get("write_type", WriteType.UNKNOWN)),
        ch_repeat_s=_given(ch.get("repeat_every_s")),
        expires_after_s=_given(setpoint.get("expires_after_s")),
    )


def safety_from_file(behaviour: Mapping[str, Any]) -> ConnectionSafety:
    """The safety layer from a device's checked file (T6): how heating stops, the lowest
    lapsing setpoint and its release by 0, the hand-back's method and what confirms it."""
    setpoint = behaviour.get("setpoint") or {}
    ch = behaviour.get("ch") or {}
    hand_back = behaviour.get("hand_back") or {}
    return ConnectionSafety(
        off_method=ch.get("off_method"),
        off_setpoint_c=_given(ch.get("off_setpoint_c")),
        falls_back_s=_given(ch.get("falls_back_s")),
        min_c=_given(setpoint.get("min_c")),
        zero_releases=setpoint.get("zero_releases") is True,
        hand_back=hand_back.get("method"),
        confirmed_by=hand_back.get("confirmed_by"),
    )


def form_from_file(behaviour: Mapping[str, Any], route: Mapping[str, Any]) -> ConnectionForm:
    """What the forms take from a route's checked device file (T5): the route's setup fields,
    hint and suggestions, the device's ticks and known limits; and, for a route that writes
    through an entity, the device's write types — fixed where the file says so — and its
    hand-back, where the form offers it (the check refuses a gateway's or a relay's own
    hand-back on a route that writes)."""
    texts = route.get("texts") or {}
    safety = behaviour.get("safety") or {}
    found = ConnectionForm(
        setup_fields=tuple(str(key) for key in route.get("setup_fields", ())),
        must_confirm=tuple(str(key) for key in safety.get("must_confirm", ())),
        hint=None if texts.get("hint") is None else str(texts["hint"]),
        suggest=suggestions_from_file(route),
        known_limits=tuple(str(key) for key in safety.get("known_limits", ())),
    )
    if route["transport"]["type"] != ENTITY_TRANSPORT:
        return found
    setpoint = behaviour.get("setpoint") or {}
    ch = behaviour.get("ch") or {}
    hand_back = behaviour.get("hand_back") or {}
    method = hand_back.get("method")
    timeout = hand_back.get("timeout_s")
    return replace(
        found,
        write_type=WriteType(setpoint.get("write_type", WriteType.UNKNOWN)),
        ch_write_type=WriteType(ch.get("write_type", WriteType.UNKNOWN)),
        fixed=tuple(
            key
            for key, section in (("write_type", setpoint), ("ch_write_type", ch))
            if section.get("fixed")
        ),
        hand_back=next((each for each in HandBack if each.value == method), None),
        hand_back_timeout_s=None if timeout is None else float(timeout),
    )


# What each connection can do in this run, from its checked device file, by its route's id: put
# here once the run has read the files (``use_device_files``). A connection no checked file
# gives — its file failed its check or is missing, two files give it, the files could not be
# read, none has been read yet, or a later version's route — monitors only: control is neither
# offered nor started for it.
_FROM_FILES: dict[str, ConnectionAbilities] = {}


def use_device_files(abilities: Mapping[str, ConnectionAbilities]) -> None:
    """What each connection can do from now on, as the run's checked device files give it, by
    each route's id; a connection left out monitors only."""
    _FROM_FILES.clear()
    _FROM_FILES.update((str(route), given) for route, given in abilities.items())


def offered_connections() -> tuple[str, ...]:
    """The connections the setup's first panel offers (T10): the routes the code names
    (``Connection``), in its order — each monitoring only while no checked file gives it, as
    before —, and every route the run's checked device files give that the code does not name,
    by its id, before the catch-alls: a new device is its file and its translated name. Never
    a route kept as another name (T11)."""
    named = {connection.value for connection in Connection}
    first = [c.value for c in Connection if c not in _LAST_OFFERED]
    by_file = sorted(
        route for route in _FROM_FILES if route not in named and route not in ROUTE_ALIASES
    )
    return (*first, *by_file, *(c.value for c in _LAST_OFFERED))


def shown_as(route: str) -> str:
    """The route the first panel shows a stored one as (T11): a route kept as another name, as
    the route it names while its own checked file gives it — chosen again, it stays as stored;
    one no checked file gives is chosen again, as any other (T10). Every other route as
    itself."""
    target = ROUTE_ALIASES.get(route)
    if target is None or connection_abilities(route) is None:
        return route
    return target.value


def connection_abilities(connection: str) -> ConnectionAbilities | None:
    """What the connection can do, from its checked device file; ``None`` where no checked file
    gives it — it monitors only."""
    return _FROM_FILES.get(connection)


def connection_modes(connection: str) -> tuple[ControlMode, ...]:
    """The modes the connection offers (decision 6); monitoring only where no checked file gives
    it."""
    abilities = connection_abilities(connection)
    return (ControlMode.MONITOR,) if abilities is None else abilities.modes


def boiler_class_for(connection: str, mode: ControlMode) -> BoilerClass | None:
    """The boiler class, no longer asked (decision 2), from the connection's device file;
    ``None`` where no checked file gives it — the class stored stays."""
    abilities = connection_abilities(connection)
    return None if abilities is None else abilities.class_for(mode)


def connection_write_path(connection: str) -> WritePath | None:
    """The write path the connection writes through (decision 2); ``None`` for one that writes
    nothing, or that no checked file gives."""
    abilities = connection_abilities(connection)
    return None if abilities is None else abilities.write_path


def connection_topologies(connection: str) -> frozenset[Topology]:
    """The topologies the connection takes; none where no checked file gives it."""
    abilities = connection_abilities(connection)
    return frozenset() if abilities is None else abilities.topologies


def suggestions_from_file(route: Mapping[str, Any]) -> Suggestions:
    """How a route's checked device file suggests the device's entities (T5): by unique ID, its
    keys; by MQTT topic, the topics it listens to under its prefix — every signal by its own, an
    extra field by its signal's — and the domains suggested last; else nothing."""
    suggest = route.get("suggest") or {}
    by = suggest.get("by", NO_SUGGESTION)
    if by == BY_UNIQUE_ID:
        return Suggestions(BY_UNIQUE_ID, keys=tuple(suggested_keys(route).items()))
    if by != BY_TOPIC:
        return Suggestions()
    last = suggest.get("last_domains") or {}
    return Suggestions(
        BY_TOPIC,
        prefix=str((route.get("readings") or {}).get("listen_prefix", "")),
        labels=tuple(suggested_labels(route).items()),
        last_domains=tuple(
            (str(field), tuple(str(domain) for domain in domains))
            for field, domains in last.items()
        ),
    )


def connection_form(connection: str) -> ConnectionForm | None:
    """What the forms take from the connection's device file (T5); ``None`` where no checked
    file gives it — the forms then ask nothing of it they could not use."""
    abilities = connection_abilities(connection)
    return None if abilities is None else abilities.form


def connection_fixed_write_types(connection: str | None) -> dict[str, WriteType]:
    """The write types the connection's checked device file fixes (T5, ``ConnectionForm.fixed``):
    ESPHome holds its setpoint and heating switch, EMS-ESP's setpoint lapses. The form never asks
    them, so they win over any type stored — one kept from another connection, or saved before
    the file fixed it —, in what control runs with and in what the next save stores. None where
    the connection fixes none or no checked file gives it: a type stored stays as it is."""
    form = None if connection is None else connection_form(connection)
    if form is None:
        return {}
    types = {"write_type": form.write_type, "ch_write_type": form.ch_write_type}
    return {key: types[key] for key in form.fixed}


def safety_for(connection: str | None, path: object) -> ConnectionSafety:
    """The safety layer control runs with through the stored write path ``path`` (T6): the
    connection's checked device file's, where its route writes through that path; else the
    path's own (``PATH_SAFETY``) — an entry stored before the connection question, a connection
    no checked file gives, or a path left from another connection: a hand-back owed goes out,
    and is judged, through the path the boiler was taken with. Nothing known without a path."""
    write_path = _stored_path(path)
    if write_path is None:
        return ConnectionSafety()
    abilities = _file_through(connection, write_path)
    return PATH_SAFETY[write_path] if abilities is None else abilities.safety


def _stored_path(path: object) -> WritePath | None:
    try:
        return WritePath(str(path)) if path else None
    except ValueError:
        return None


def _file_through(connection: str | None, path: WritePath) -> ConnectionAbilities | None:
    """The connection's checked device file, where its route writes through ``path``."""
    abilities = None if connection is None else connection_abilities(connection)
    return abilities if abilities is not None and abilities.write_path is path else None


def control_safety(control: ControlOptions) -> ConnectionSafety:
    """The safety layer the control options run with (``safety_for``)."""
    return safety_for(control.connection, control.write_path)


def writing_for(connection: str | None, path: object) -> ConnectionWriting:
    """How control writes through the stored write path ``path`` (T7): as the connection's
    checked device file says, where its route writes through that path; else as the path's
    writer wrote before the files (``PATH_WRITING``) — an entry stored before the connection
    question, a connection no checked file gives, or a path left from another connection: a
    hand-back owed goes out through the commands the boiler was taken with. Nothing known
    without a path."""
    write_path = _stored_path(path)
    if write_path is None:
        return ConnectionWriting()
    abilities = _file_through(connection, write_path)
    return PATH_WRITING[write_path] if abilities is None else abilities.writing


def control_writing(control: ControlOptions) -> ConnectionWriting:
    """How the control options write (``writing_for``)."""
    return writing_for(control.connection, control.write_path)


def options_taken_with(
    section: object, installation: Installation, options: Mapping[str, Any]
) -> ControlOptions | None:
    """The control options a stored session took the boiler with (``taken_with``), for the
    hand-back it owes: the write path and its targets as stored — the MQTT topics and the
    read-backs from the entry ``options`` only where the section names none, as for the options'
    own section (``with_boiler_inputs``) —, with the safety and the writing of the connection's
    checked device file where its route writes through that path, else the path's own
    (``PATH_SAFETY``, ``PATH_WRITING``) and the write types stored. ``None`` where they cannot be
    read or control nothing."""
    if not isinstance(section, Mapping):
        return None
    boiler = options.get(BOILER)
    connection = boiler.get("connection") if isinstance(boiler, Mapping) else None
    path = _stored_path(section.get("write_path"))
    if not isinstance(connection, str) or path is None or _file_through(connection, path) is None:
        connection = None
    try:
        stored: Mapping[str, Any] = with_boiler_inputs(section, boiler, options.get(SIGNALS))
        control = parse_control(stored, installation, None, connection=connection)
    except Exception:  # whatever cannot be read: nothing is handed back through it
        return None
    return control if control.configured else None


def hand_back_route(control: ControlOptions) -> tuple[object, ...]:
    """Where a hand-back through these options goes, and where its release is read: the write
    path with the gateway, the firmware's topics, the entities written or the relay, and the
    read-backs. A hand-back owed goes through the options the boiler was taken with wherever
    their route is not the route of the options now."""
    path = control.write_path
    if path is WritePath.RELAY:
        return (path, control.relay.entity)
    if path is WritePath.OPENTHERM_GW:
        where: tuple[object, ...] = (control.gateway_id,)
    elif path is WritePath.OTGW_MQTT:
        where = (control.mqtt_top, control.mqtt_node)
    else:
        where = (control.setpoint_entity, control.ch_entity, control.hand_back_entity)
    return (path, *where, control.confirmed_entity, control.ch_confirmed_entity)


def route_lapse_s(control: ControlOptions) -> float | None:
    """I23.5: within how long the boiler's device lets go of the setpoint by itself — the
    connection's checked device file's ``setpoint.expires_after_s`` where its route writes
    through the stored write path (the loader passes it on); on a gateway path no checked file
    gives, the OTGW's own minute (``PATH_WRITING``); on a picked entity whose file gives none,
    the device's timeout as stored. ``None`` where none is known — whatever its size: the carry
    refuses one above ``CARRY_LAPSE_MAX_S`` itself."""
    if not control.configured:
        return None
    path = control.write_path
    if path not in OTGW_PATHS and path is not WritePath.ENTITY:
        return None
    given = control_writing(control).expires_after_s
    if given is not None or path is not WritePath.ENTITY:
        return given
    minutes = control.hand_back_timeout_stored
    if isinstance(minutes, bool) or not isinstance(minutes, int | float):
        return None
    return minutes * MINUTE if math.isfinite(minutes) and minutes > 0 else None


def _lapse_carried(lapse: float | None) -> bool:
    return (
        lapse is not None
        and not isinstance(lapse, bool)
        and math.isfinite(lapse)
        and 0 < lapse <= CARRY_LAPSE_MAX_S
    )


def lapses_by_itself(control: ControlOptions, lapse: float | None) -> bool:
    """I23.5 (R1.6): the route lets go of the plugin's value by itself within ``lapse``
    (``route_lapse_s``), known and at most ``CARRY_LAPSE_MAX_S``. The OTGW through either path:
    its setpoint written as expiring, its release as the hand-back, stand-alone with nothing on
    the thermostat terminals or with an OpenTherm thermostat. A writable entity (EMS-ESP's, a
    picked one, D5): its setpoint declared expiring, the timeout hand-back, no heating switch or
    one declared expiring, and the device's timeout read raw — 1 min stored; nothing stored or
    an empty field only where the connection's checked file declares a timeout of 60 s. Never a
    held or unknown setpoint, a value or switch hand-back, or the relay."""
    if not control.configured or not _lapse_carried(lapse):
        return False
    if control.write_type is not WriteType.EXPIRING:
        return False
    path = control.write_path
    if path in OTGW_PATHS:
        return gateway_release_hands_back(control) and (
            (
                control.topology is Topology.GATEWAY_STANDALONE
                and control.thermostat_kind is ThermostatKind.NONE
            )
            or (
                control.topology is Topology.GATEWAY_WITH_THERMOSTAT
                and control.thermostat_kind is ThermostatKind.OPENTHERM
            )
        )
    if path is not WritePath.ENTITY or control.hand_back is not HandBack.TIMEOUT:
        return False
    if control.ch_entity and control.ch_write_type is not WriteType.EXPIRING:
        return False  # a held or unknown heating switch keeps what it was given
    stored = control.hand_back_timeout_stored
    if stored is None:
        file = _file_through(control.connection, WritePath.ENTITY)
        return file is not None and file.form.hand_back_timeout_s == MINUTE
    return not isinstance(stored, bool) and isinstance(stored, int | float) and stored == 1


def carry_route(control: ControlOptions) -> tuple[object, ...]:
    """I23.5 (R1.7): what a carry through a settings save must find the same in the options
    saved: the hand-back's route (``hand_back_route``) with the connection, the topology, the
    answer on the thermostat terminals, both write types, whether the heating switch is
    written, the hand-back's method, the device's timeout as stored and the route's lapse."""
    return (
        *hand_back_route(control),
        control.connection,
        control.topology,
        control.thermostat_kind,
        control.write_type,
        control.ch_write_type,
        control.loop.ch_writes,
        control.hand_back,
        control.hand_back_timeout_stored,
        route_lapse_s(control),
    )


def _repeat_s(
    given: WriteType, every_s: float | None, used: WriteType, kind: WriteType, code_s: float
) -> float:
    """How often a value control writes as ``used`` goes out again, where ``used`` is ``kind``
    (an expiring value's keep-alive, a held one's refresh): the device file's repeat (T7), where
    the file gives the value as that type — its check keeps a lapsing one to two repeats per
    lapse at least, a held one to the code's refresh at most —; else the code's ``code_s``."""
    if used is kind and given is used and every_s is not None:
        return every_s
    return code_s


def gateway_read_back_confirms(control: ControlOptions) -> bool:
    """The hand-back is confirmed by the gateway's own read-back, where the OpenTherm
    thermostat's request counts too (PB-10): ``hand_back.confirmed_by: separate_read_back``. The
    gateway's commands return proving nothing, so control takes the boiler only once that
    read-back holds a value (P-21), and the guards follow it."""
    return control_safety(control).confirmed_by == SEPARATE_READ_BACK


def gateway_release_hands_back(control: ControlOptions) -> bool:
    """The hand-back is the gateway's release — ``CS=<lowest>``, ``CH=1``, then ``CS=0``, in the
    code's order — whose read-back shows 0 once released: ``hand_back.method:
    gateway_release`` (the check: only with ``zero_releases``)."""
    return control_safety(control).hand_back == GATEWAY_RELEASE


ESPHOME_SAFE_START = "esphome_safe_start"
# The ticks a device file may ask the user to confirm (``safety.must_confirm``, T5), each with
# the blocker that keeps control off until it is ticked (decision 3): the writable entity's form
# asks each, never ticked for the user. ESPHome's: its start values are safe and its API reboot
# timeout is short.
CONFIRMATION_BLOCKERS: Mapping[str, str] = MappingProxyType(
    {ESPHOME_SAFE_START: "esphome_start_not_confirmed"}
)


class ThermostatKind(StrEnum):
    """What is wired to a gateway's thermostat terminals (decision 1)."""

    OPENTHERM = "opentherm"  # an OpenTherm thermostat: it talks to the boiler
    ON_OFF = "on_off"  # an on/off contact: the gateway turns it into a heating request
    NONE = "none"  # nothing: the gateway is the master
    UNKNOWN = "unknown"  # "I don't know"


class HandBack(StrEnum):
    VALUE = "value"  # write a hand-back value to the setpoint entity
    TIMEOUT = "timeout"  # stop writing: the device's own timeout hands back
    SWITCH = "switch"  # turn off an entity that enables external control


class ValueEffect(StrEnum):
    """What the hand-back value does on the device, as the user declares it."""

    OWN_CONTROL = "own_control"  # the device's own control resumes
    HEATING_STOPS = "heating_stops"


class HandBackEffect(StrEnum):
    """What handing control back leads to, shown to the user."""

    THERMOSTAT_TAKES_OVER = "thermostat_takes_over"
    HEATING_STOPS = "heating_stops"  # a gateway without a thermostat: no heat until control
    DEVICE_DECIDES = "device_decides"  # a controller on the HA side: its own fallback applies
    # The user ticked "the boiler has its own room controller" (answer F): it takes over.
    OWN_CONTROL_RESUMES = "own_control_resumes"
    # A relay goes to its rest state (X8, R9): "off" — heat only from a thermostat in parallel;
    # "on" — the boiler heats by its own setting.
    RELAY_RESTS_OFF = "relay_rests_off"
    RELAY_RESTS_ON = "relay_rests_on"


class AlarmReaction(StrEnum):
    INFO = "info"
    HAND_BACK = "hand_back"


# T4: the connection's route is given by no checked device file — its file failed its check or
# is missing, two files give it, or the files could not be read: monitoring only.
DEVICE_FILE_NOT_CHECKED = "device_file_not_checked"
# I19.2: control would write heating water into hot water's setpoint, or switch hot water off.
HOT_WATER_CONTROL_CLASH = "control_entity_is_hot_water_control"
# I19.6: a read-back that is also an entity the options name in another role — control would
# judge its writes, and a hand-back's release, by another entity's value.
READ_BACK_IN_ANOTHER_ROLE = "read_back_in_another_role"
# I28.1: a circuit behind a mixing valve the plugin runs — a setting missing, an entity in two
# roles, or on the relay path, which sets no water temperature.
MIXING_INCOMPLETE = "mixing_incomplete"
MIXING_ENTITY_IN_TWO_ROLES = "mixing_entity_in_two_roles"
MIXING_ON_RELAY = "mixing_on_relay"
# EN 1264-4 §4.2.2.5.1: a floor behind a mixing valve the plugin runs without its own safety
# limiter confirmed.
MIXING_FLOOR_LIMITER = "mixing_floor_limiter_not_confirmed"
# W32: two or more circuits fed straight from the boiler, one of which has not said what its water
# is; a circuit with water of its own that lacks its curve or its temperature.
CIRCUITS_WATER_NOT_ANSWERED = "circuits_water_not_answered"
CIRCUIT_WATER_INCOMPLETE = "circuit_water_incomplete"
# W32 (R6.3): a circuit the boiler mixes itself. The connection cannot set it: an OpenTherm
# Gateway until its firmware is repaired and the plugin follows, or any other way. On EMS-ESP,
# whether a control unit of the boiler runs it is not said, or one does. One of its entities is
# missing, of the wrong kind or of use elsewhere; whether it feeds a floor is not said, or a floor
# on it is without its highest water; more than one such circuit. That the boiler says it has none
# is no blocker: that circuit alone is not set (``core.second_circuit``).
SECOND_GATEWAY_FAULTY = "second_circuit_gateway_faulty"
SECOND_NOT_SETTABLE = "second_circuit_not_settable"
SECOND_CONTROL_UNIT_NOT_ANSWERED = "second_circuit_control_unit_not_answered"
SECOND_CONTROL_UNIT = "second_circuit_control_unit"
SECOND_TWO = "second_circuit_two"
SECOND_ENTITIES_MISSING = "second_circuit_entities"
SECOND_FLOOR_NOT_ANSWERED = "second_circuit_floor_not_answered"
SECOND_WITHOUT_MAX_FLOW = "second_circuit_without_max_flow"
# Everything ``config_blockers`` may report (translation keys).
CONFIG_BLOCKERS = (
    # I6 (decision 6): monitoring only — chosen on purpose.
    "control_mode_monitor",
    # T4: no checked device file gives the connection: monitoring only.
    DEVICE_FILE_NOT_CHECKED,
    "no_write_path",
    # I6 (decisions 2, 3): the control section suits the connection; ESPHome's safe start.
    "connection_not_for_path",
    "topology_not_for_connection",
    "esphome_start_not_confirmed",
    # X8: the write path suits the boiler class — a setpoint path a flow-setpoint boiler, the
    # relay an on/off boiler; the other classes are monitored only.
    "boiler_class_no_control",
    "path_not_for_boiler_class",
    "no_setpoint_entity",
    "write_type_not_supported",
    "no_hand_back",
    "timeout_needs_expiring_writes",
    "no_gateway",
    "no_mqtt_topic",
    "mqtt_topic_invalid",  # a wildcard or a space in a topic level (PB-70)
    "no_confirmed_setpoint",
    "thermostat_setpoint_same_as_read_back",  # PB-70
    # I19.6: a read-back that is an entity the options name in another role.
    READ_BACK_IN_ANOTHER_ROLE,
    "no_topology",
    "one_direct_circuit_only",
    "underfloor_without_max_flow",
    # I14.1: whether the straight circuit feeds underfloor loops without a mixer, not answered.
    "underfloor_not_answered",
    CIRCUITS_WATER_NOT_ANSWERED,
    CIRCUIT_WATER_INCOMPLETE,
    # I12: no helper for VT's central boiler picked, or one that is no input_boolean.
    "no_vt_boiler_helper",
    # The owner's decision of 2026-11-30: a low-temperature or standard boiler without a lowest
    # water temperature entered for it — its manual's value; an entry stored as "not condensing"
    # before the technology was asked — which one, and that value.
    "lowest_water_from_manual",
    "boiler_technology_not_answered",
    "off_setpoint_not_below_hard_min",
    "hand_back_switch_not_writable",
    "hand_back_value_above_max",
    "off_setpoint_near_hand_back_value",
    # X5: what the form refuses, for options that reach the plugin without it.
    "hand_back_switch_is_heating_switch",
    "entity_for_two_signals",
    # I19.2: an entity control writes or reads is one of the user's hot-water controls.
    HOT_WATER_CONTROL_CLASH,
    "topology_not_for_path",
    "hard_min_not_below_design_flow",
    # PB-26: the lowest water temperature above a maximum — the hand-back's first part.
    "hard_min_above_max",
    "no_heating_switch",
    # X6: what is wired to the gateway's thermostat terminals (decision 1).
    "thermostat_on_off",
    "thermostat_kind_unknown",
    "thermostat_kind_dont_know",  # "I don't know" answered, not the missing answer (PB-73)
    "thermostat_kind_contradicts_topology",
    # X8: water-temperature control needs the boiler link mapped; the relay path its relay, as a
    # switch or a boiler thermostat entity used in no other role, and the separate-contact tick.
    "no_flame_signal",
    "no_flow_signal",
    "no_relay_entity",
    "relay_domain_not_supported",
    "relay_in_another_role",
    "relay_contact_not_confirmed",
    # I28.1: a circuit behind a mixing valve the plugin runs lacks a setting (its highest water
    # temperature, its target, the mixed water's sensor, its drive or the drive's entity); one of
    # its entities is in another role; it sits on the relay path, which sets no water.
    MIXING_INCOMPLETE,
    MIXING_ENTITY_IN_TWO_ROLES,
    MIXING_ON_RELAY,
    MIXING_FLOOR_LIMITER,
    # W32: a circuit the boiler mixes itself.
    SECOND_GATEWAY_FAULTY,
    SECOND_NOT_SETTABLE,
    SECOND_CONTROL_UNIT_NOT_ANSWERED,
    SECOND_CONTROL_UNIT,
    SECOND_TWO,
    SECOND_ENTITIES_MISSING,
    SECOND_FLOOR_NOT_ANSWERED,
    SECOND_WITHOUT_MAX_FLOW,
)
OTGW_PATHS = frozenset({WritePath.OPENTHERM_GW, WritePath.OTGW_MQTT})
# Write types control may use: nothing the boiler stores in its memory.
WRITABLE_TYPES = frozenset({WriteType.EXPIRING, WriteType.HELD})
CONTROLLABLE_TOPOLOGIES = frozenset(Topology)
# The topologies with thermostat terminals: each asks what is wired to them (decision 1).
GATEWAY_TOPOLOGIES = frozenset({Topology.GATEWAY_STANDALONE, Topology.GATEWAY_WITH_THERMOSTAT})
# The kind each gateway topology cannot have: an OpenTherm thermostat means "with a thermostat",
# nothing means stand-alone.
_CONTRADICTING_KIND = MappingProxyType(
    {
        Topology.GATEWAY_STANDALONE: ThermostatKind.OPENTHERM,
        Topology.GATEWAY_WITH_THERMOSTAT: ThermostatKind.NONE,
    }
)
# The topologies each write path can control with (P-44): the paths through a built-in OTGW need
# a gateway topology; "virtual" is a controller on the Home Assistant side, reached through an
# entity. The relay path has no topology (X8).
PATH_TOPOLOGIES: Mapping[WritePath, frozenset[Topology]] = MappingProxyType(
    {
        WritePath.RELAY: frozenset(),
        WritePath.OPENTHERM_GW: frozenset(
            {Topology.GATEWAY_STANDALONE, Topology.GATEWAY_WITH_THERMOSTAT}
        ),
        WritePath.OTGW_MQTT: frozenset(
            {Topology.GATEWAY_STANDALONE, Topology.GATEWAY_WITH_THERMOSTAT}
        ),
        WritePath.ENTITY: frozenset(CONTROLLABLE_TOPOLOGIES),
    }
)
# The relay step's answers (X8): the relay, its own settings as the user declares them, and the
# power above which the boiler counts as heating.
RELAY_KEYS = (
    "relay_entity", "relay_is_separate_contact", "relay_reports_state", "relay_power_on_state",
    "relay_off_timer", "relay_off_timer_min", "relay_repeat_s", "relay_rest_state",
    "boiler_heats_above_w",
)  # fmt: skip
# The answers of the writable-entity step — what control writes to, and how it hands back —
# dropped when the write path changes (P-71: one list; X6 and X8 add their keys here).
TARGET_KEYS = (
    "setpoint_entity", "write_type", "ch_entity", "ch_write_type", "hand_back",
    "hand_back_value", "hand_back_value_effect", "hand_back_entity", "hand_back_entity_write_type",
    "hand_back_timeout_min", "own_room_controller", ESPHOME_SAFE_START, *RELAY_KEYS,
)  # fmt: skip
# The "Boiler interface" item's answers kept in the control section, where they were stored
# before the item (I8, decision D2; Claude's call: the storage stays): the gateway, how it sits
# between thermostat and boiler, what is on its thermostat terminals, the thermostat's own
# request, the restart indicator. The firmware's MQTT topics are the connection's (one copy).
INTERFACE_CONTROL_KEYS = (
    "gateway_id", "topology", "thermostat_kind", "thermostat_setpoint_entity", "restart_entity",
)  # fmt: skip
MQTT_TOPIC_KEYS = ("mqtt_top", "mqtt_node")
# The control section's keys that name an entity (P-19: a rename is followed there, a removal
# told).
ENTITY_KEYS = (
    "setpoint_entity", "ch_entity", "hand_back_entity", "confirmed_entity", "ch_confirmed_entity",
    "thermostat_setpoint_entity", "restart_entity", "relay_entity", VT_HELPER,
)  # fmt: skip
# What a hand-back goes through: fixed while one is owed — for a relay, the relay and its rest
# state.
HAND_BACK_KEYS = (
    "setpoint_entity", "ch_entity", "hand_back", "hand_back_value", "hand_back_value_effect",
    "hand_back_entity", "hand_back_entity_write_type", "gateway_id", "mqtt_top", "mqtt_node",
    "relay_entity", "relay_rest_state",
)  # fmt: skip
# What judges a hand-back's release, by what confirms it (T6), or shapes what it writes first
# (PB-09): fixed as ``HAND_BACK_KEYS`` are — the read-backs, the write types, the device's
# timeout, and a gateway's own read-back and the thermostat's request, which confirms a
# gateway's hand-back (PB-10). The lowest water temperature and the thermostat's request only
# while a hand-back is owed: one made after a change writes the new lowest first and is judged
# by it, and the request judges nothing while control holds the boiler. The relay's own state
# is its relay's: fixed already.
RELEASE_JUDGED_BY: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        ENTITY_READ_BACK: (
            "confirmed_entity", "ch_confirmed_entity", "write_type", "ch_write_type",
            "hand_back_timeout_min", "hard_min",
        ),
        SEPARATE_READ_BACK: ("confirmed_entity", "hard_min", "thermostat_setpoint_entity"),
    }
)  # fmt: skip
FIXED_WHILE_OWED_ONLY = frozenset({"hard_min", "thermostat_setpoint_entity"})
# The relay's own settings unanswered: each its cautious reading (R3; provisional, K4) — its
# state report "I don't know" (blind repeats), its state after a power cut "I don't know" (maybe
# on), a timer "I don't know" (it may have one), the rest state "off", the tick not given. The
# repeat interval empty means 300 s; no power threshold means the power proves nothing.
RELAY_DEFAULTS: Mapping[str, Any] = MappingProxyType(
    {
        "relay_reports_state": RelayReports.UNKNOWN.value,
        "relay_power_on_state": RelayPowerOn.UNKNOWN.value,
        "relay_off_timer": RelayTimer.UNKNOWN.value,
        "relay_rest_state": RelayRest.OFF.value,
        "relay_is_separate_contact": False,
    }
)
RELAY_DOMAINS = ("switch", "climate")  # a switch, or a boiler thermostat entity (never a helper)
# A declared switch-off timer, in minutes: 10 to 120 — the shortest the plugin takes for the
# relay's own (decided by the user 2026-10-03, K4.2).
RELAY_TIMER_MIN = (TIMER_MIN_S / MINUTE, TIMER_MAX_S / MINUTE)
# The device's own timeout of the timeout hand-back, in minutes (decision 5 of 0.2.3): 1 to 60,
# and the shortest where none is stored (provisional, K4).
HAND_BACK_TIMEOUT_MIN = (DEVICE_TIMEOUT_BOUNDS_S[0] / MINUTE, DEVICE_TIMEOUT_BOUNDS_S[1] / MINUTE)
HAND_BACK_TIMEOUT_DEFAULT_MIN = DEVICE_TIMEOUT_DEFAULT_S / MINUTE
RELAY_HEATS_ABOVE_W = (10.0, 10000.0)  # the power above which the boiler counts as heating
# Boiler classes the plugin monitors only: nothing it can write controls them.
_MONITOR_ONLY_CLASSES = frozenset({BoilerClass.CURVE_ONLY, BoilerClass.READ_ONLY})
# Decision 11 (S-39; K4, closed on 2026-12-08, left it standing, even where the research is
# favourable): control without a heating switch the boiler does not store is blocked — "off"
# would be a low setpoint, and whether that stops the boiler and its pump is not known. Such
# installations get the monitor. The one place that lifts the block.
OFF_AS_LOW_SETPOINT_ALLOWED = False
# Decision 7's allow-list (S-30, S-62), the one place that says which alarms may hand back.
# Always, with no reaction to choose: an internal error and the plugin's own monitor failing for
# five minutes (runtime blockers: control hands back, and resumes once they are gone — answer I);
# the lost boiler link (X2's stale-link rule, resuming by itself; not for a relay, whose own
# alarm only informs, X8); another controller writing to the boiler, which makes the plugin step
# aside — the whole safe hand-back, then a latch (decision 6, answer H); and heating off ignored
# from the start of the session, blocked and handed back like an installation without a working
# heating switch (answer O), and so heating on ignored from the start (decision 4 of 0.2.3) and a
# relay that stops taking "off" in the session (decision 6 of 0.2.3). A stored reaction for them
# is neutralised (S-11).
ALWAYS_HAND_BACK_ALARMS = frozenset(
    {
        "control_error",
        "boiler_link_lost",
        "outside_change",
        "monitor_failed",
        "heating_off_ignored",
        "heating_on_ignored",
        "relay_off_not_taken",
    }
)
# Optional, information by default: the boiler ignoring any other write — offered only where a
# thermostat or the boiler's own control takes over (``write_ignored_offered``), never on the
# relay path.
OPTIONAL_HAND_BACK_ALARMS = frozenset({"write_ignored"})
# Every other alarm informs — every monitor alarm, a failed write, and each alarm added later
# (a new alarm informs by default): nothing the plugin counts, times or measures holds heating
# against VT (principle 12). Stopping heating for a boiler fault follows the boiler's own logic
# (boiler protection), not an alarm.
_NOT_FOR_RELAY = frozenset({"boiler_link_lost"})
# "Off" sent as a low setpoint at least this far below the lowest water temperature (P-43,
# decided): the boiler sees a change, and the guard's 0.5 K tolerance tells the two apart.
OFF_BELOW_LOWEST_K = 1.0
# The exponent an earlier version's curve took where the user entered none, by its rooms'
# emitters (I12.17), 1.3 with none: the I14.11 migration fits a slope to that curve
# (``exponent_before``). Nothing else reads them.
EXPONENT_BY_EMITTER = {
    EmitterType.RADIATOR: 1.3,
    EmitterType.CONVECTOR: 1.4,
    EmitterType.UNDERFLOOR: 1.1,
}
EXPONENT_BEFORE_DEFAULT = 1.3
# "Off" sent as a low setpoint this close to a hand-back value that returns the boiler to its own
# control would hand the boiler back instead of stopping heating (S-49).
OFF_NEAR_HAND_BACK_K = 0.5
# Hand-back effects where the heating part leaves heating as it is: the hand-back stops heating —
# a relay resting "off" included (its writer goes to the rest state, never "on" otherwise).
_HEATING_LEFT_AS_IT_IS = frozenset({HandBackEffect.HEATING_STOPS, HandBackEffect.RELAY_RESTS_OFF})


@dataclass(frozen=True, slots=True)
class RelayOptions:
    """The relay path's answers (X8, R3): the relay, and its own settings as the user declared
    them — the plugin cannot read them."""

    entity: str | None = None
    reports: RelayReports = RelayReports.UNKNOWN
    power_on: RelayPowerOn = RelayPowerOn.UNKNOWN
    timer: RelayTimer = RelayTimer.UNKNOWN
    timer_min: float | None = None  # a declared length, 10–120 min
    repeat_s: float = REPEAT_DEFAULT_S
    rest: RelayRest = RelayRest.OFF
    heats_above_w: float | None = None  # None: the boiler's power proves nothing
    separate_contact: bool = False  # answer G: control does not start without it

    @property
    def config(self) -> RelayConfig:
        """The relay rule's settings."""
        timer_s = None if self.timer_min is None else self.timer_min * MINUTE
        return RelayConfig(self.reports, self.power_on, self.timer, timer_s, self.repeat_s)

    @property
    def rests_on(self) -> bool:
        return self.rest is RelayRest.ON


@dataclass(frozen=True, slots=True)
class MixingOptions:
    """I28.1: a circuit behind a mixing valve the plugin runs, as control drives it: its mixed
    water's sensor (the circuit's own flow sensor), its drive and the drive's entity — A's target
    entity, B's valve —, and whether its settings are complete (``ControlConfig.mixing`` holds it
    then)."""

    circuit_id: str
    sensor: str | None = None
    drive: MixingDrive | None = None
    entity: str | None = None
    complete: bool = False
    # A room on it is underfloor, and the floor's own safety limiter is not confirmed.
    limiter_missing: bool = False


@dataclass(frozen=True, slots=True)
class SecondOptions:
    """W32 (R6.3): the circuit the boiler mixes itself, as control sets it: through what, its
    entities, its highest water, and whether its pump command carries its water."""

    circuit_id: str
    device: SecondDevice
    setpoint: str
    switch: str
    present: str | None = None
    active: str | None = None
    read_back: str | None = None  # a sensor of its own; ``None``: the number reads itself back
    maximum: float | None = None
    pump_with_setpoint: bool = True

    @property
    def entities(self) -> tuple[str, ...]:
        """Every entity it writes or reads."""
        found = (self.setpoint, self.switch, self.present, self.active, self.read_back)
        return tuple(e for e in found if e)


@dataclass(frozen=True, slots=True)
class ControlOptions:
    write_path: WritePath | None = None
    setpoint_entity: str | None = None
    ch_entity: str | None = None
    write_type: WriteType = WriteType.UNKNOWN
    ch_write_type: WriteType = WriteType.UNKNOWN
    hand_back: HandBack | None = None
    hand_back_value: float | None = None  # never assumed: 0 means different things on devices
    hand_back_value_effect: ValueEffect | None = None
    hand_back_entity: str | None = None
    # What the device does with the external-control switch (P-40): never assumed.
    hand_back_entity_write_type: WriteType = WriteType.UNKNOWN
    # The timeout method: the device's own timeout, after which it lets go of the last value it
    # was given — the release is judged from it, and the alarm comes three minutes after it.
    hand_back_timeout_s: float = DEVICE_TIMEOUT_DEFAULT_S
    # I23.5: the device's timeout as stored, in minutes, read raw — never as the reading above
    # takes it, which reads what cannot be read as 1 min (``stored_timeout_min``).
    hand_back_timeout_stored: float | str | None = None
    gateway_id: str | None = None
    mqtt_top: str | None = None
    mqtt_node: str | None = None
    confirmed_entity: str | None = None
    ch_confirmed_entity: str | None = None  # echoes heating on/off as the boiler gets it
    topology: Topology | None = None
    # What is wired to the gateway's thermostat terminals (decision 1); ``None``: no answer
    # stored, or one this version cannot read. Only a gateway topology reads it.
    thermostat_kind: ThermostatKind | None = None
    loop: LoopConfig = field(default_factory=lambda: LoopConfig(ControlConfig(HeatingCurve())))
    alarm_reactions: Mapping[str, AlarmReaction] = field(default_factory=dict)
    # With an OpenTherm thermostat on a gateway: the thermostat's own requested water setpoint,
    # which a fall-back after an outage shows (a lost command, not another controller).
    thermostat_setpoint_entity: str | None = None
    # A sensor that shows the gateway's or device's restarts — an uptime starting again, a restart
    # counter going up, a boot time moving — a trace of an outage (Q3.7; none by default).
    restart_entity: str | None = None
    # "The boiler has its own room controller" (answers F, M): with every zone unknown, the
    # boiler is handed back to it; not ticked by default. It counts only where it is offered.
    own_room_controller: bool = False
    relay: RelayOptions = field(default_factory=RelayOptions)  # the relay path (X8)
    # The setup's first answers (I6, decisions 1 and 6), carried even where control is not set
    # up; ``None``: an entry made before the question.
    connection: str | None = None  # the route's id (T10)
    control_mode: ControlMode | None = None
    # Decision 3: the user's tick that the ESP's start values are safe and its API
    # reboot_timeout short; control on ESPHome does not start without it.
    esphome_safe_start: bool = False
    # I12: the helper VT's central boiler switches — its state is VT's decision.
    vt_boiler_helper: str | None = None
    # The owner's decision of 2026-11-30: a low-temperature or standard boiler has no lowest
    # water temperature entered for it — control waits for its manual's value; an entry stored
    # as "not condensing" before the technology was asked — control waits for both answers.
    lowest_water_from_manual: bool = False
    boiler_technology_not_answered: bool = False
    # No lowest water stored and none by default (a standard boiler, or one stored as "not
    # condensing" before the question): the limits' lowest only stands in; the page shows "—".
    lowest_water_stand_in: bool = False
    # I28.1: the circuits behind a mixing valve the plugin runs, with their entities.
    mixing: tuple[MixingOptions, ...] = ()
    # W32 (R6.3): the circuit the boiler mixes itself, where its settings are complete and the
    # connection can set it.
    second: SecondOptions | None = None
    # W33-D13: why the stored outdoor cut-off cannot be used (``CutoffProblem``'s value, or
    # ``CUTOFF_SWITCH_PROBLEM``); ``None`` where it can, or is off. Its repair issue names it; the
    # cut-off is off meanwhile (``ControlConfig.outdoor_cutoff`` keeps the bad value) and control
    # runs.
    outdoor_cutoff_problem: str | None = None
    # W61 (R9): why the stored guard of open valves cannot be used (``GuardProblem``'s value, or
    # ``GUARD_SWITCH_PROBLEM``); ``None`` where it can, or is off. Its repair issue names it; the
    # guard holds nothing meanwhile (``ControlConfig.valve_guard`` keeps the bad value) and
    # control runs.
    valve_guard_problem: str | None = None
    # W4: whether the stored least pause cannot be used (``pause_problem``, or a switch that is no
    # yes or no); ``False`` where it can, or is off. Its repair issue names it; the pause holds
    # nothing meanwhile (``ControlConfig.least_pause`` keeps the bad value) and control runs.
    least_pause_problem: bool = False

    @property
    def configured(self) -> bool:
        return self.write_path is not None

    def reaction(self, alarm: str) -> AlarmReaction:
        """What an active alarm does (decision 7): the allow-list's fixed hand-backs; the user's
        choice for an ignored write, where it is offered; information for anything else,
        whatever is stored — this is how stored reactions no longer allowed are neutralised."""
        relay = self.write_path is WritePath.RELAY
        if alarm in ALWAYS_HAND_BACK_ALARMS and not (relay and alarm in _NOT_FOR_RELAY):
            return AlarmReaction.HAND_BACK
        if alarm in OPTIONAL_HAND_BACK_ALARMS and _write_ignored_offered(self):
            return self.alarm_reactions.get(alarm, AlarmReaction.INFO)
        return AlarmReaction.INFO

    @property
    def entities(self) -> tuple[str, ...]:
        """Entities the control part reads (read-back) or writes."""
        found = (
            self.setpoint_entity,
            self.ch_entity,
            self.hand_back_entity,
            self.confirmed_entity,
            self.ch_confirmed_entity,
            self.thermostat_setpoint_entity,
            self.restart_entity,
            self.relay.entity,
        )
        return tuple(e for e in found if e)


def map_control_entities(
    section: Mapping[str, Any], visit: Callable[[str, str], str]
) -> dict[str, Any]:
    """A control section — the options' own, or one stored with the control state ("taken
    with") — rebuilt with ``visit(key, entity)`` for every entity it names (``ENTITY_KEYS``, and
    W66, W67: each room of the two lists of ``ROOM_LISTS``, while the guard of open valves is on;
    kept hidden with it off, they name nothing: not followed, not missed); everything else as it
    is, an entry of those lists that is no entity ID too."""
    result = dict(section)
    for key in ENTITY_KEYS:
        entity = section.get(key)
        if isinstance(entity, str) and entity:
            result[key] = visit(key, entity)
    for key in ROOM_LISTS if section.get(VALVE_GUARD) is True else ():
        listed = section.get(key)
        if isinstance(listed, list):
            result[key] = [visit(key, room) if names_room(room) else room for room in listed]
    return result


def rename_in_control(section: Mapping[str, Any], old: str, new: str) -> dict[str, Any]:
    """A control section with the entity ``old`` renamed ``new`` wherever it names it (P-19)."""
    return map_control_entities(section, lambda _key, entity: new if entity == old else entity)


def _checked(
    data: Mapping[str, Any], key: str, bounds: Mapping[str, tuple[float, float]] = CONTROL_BOUNDS
) -> float | None:
    """A stored control number the form bounds; none stored, ``None``. One that is not a finite
    number within its bounds — nan, inf, out of range, a flag, text — raises ``ValueError``
    naming it (PB-24)."""
    raw = data.get(key)
    if raw is None or raw == "":
        return None
    value = _number(raw)
    low, high = bounds[key]
    if value is None or not low <= value <= high:
        raise ValueError(f"{key}: {raw!r} is not a number from {low:g} to {high:g}")
    return value


def _required(
    data: Mapping[str, Any], key: str, bounds: Mapping[str, tuple[float, float]] = CONTROL_BOUNDS
) -> float:
    value = _checked(data, key, bounds)
    if value is None:
        raise ValueError(f"{key}: no value")
    return value


def _correction_limit_kept(data: Mapping[str, Any]) -> float:
    """I22: the comfort correction's limit while the correction is not offered — never read by
    control, so never a reason to leave control out: the stored one where the form would take
    it, else the default."""
    stored = _within(
        data.get("comfort_correction_max_k"), CONTROL_BOUNDS["comfort_correction_max_k"]
    )
    return float(CONTROL_DEFAULTS["comfort_correction_max_k"]) if stored is None else stored


def with_correction_off(section: Any) -> Any:
    """I22 (minor version 34, the owner's decision of 2026-12-08): the comfort correction is not
    offered in this version — a section that stored it on, or as anything but "off", stores it
    off; its limit stays as stored. A section that stored no answer, or one of another shape, is
    left as it is; so is every section while the correction is offered (a later re-enable)."""
    if (
        not comfort_correction_offered()
        and isinstance(section, Mapping)
        and "comfort_correction" in section
        and section["comfort_correction"] is not False
    ):
        return {**section, "comfort_correction": False}
    return section


def _kept_number(raw: object) -> float | None:
    """A stored number of the cut-off, the guard or the least pause kept as control reads it: any
    number as a float — NaN, ±inf and one out of range too, so the core finds it unusable —;
    anything else, a whole number too large for a float included, ``None``. Never raises."""
    if isinstance(raw, bool) or not isinstance(raw, int | float):
        return None
    try:
        return float(raw)
    except OverflowError:
        return None


def parse_outdoor_cutoff(data: Mapping[str, Any]) -> tuple[CutoffConfig, str | None]:
    """W33 (R1, W33-D13): the stored outdoor cut-off as control reads it, and why it cannot be
    used (``None`` where it can, or is off). Never raises, so it never leaves control out:
    - a key missing, or ``None``: its default (on, 20 °C, 1 K);
    - the switch off (a usable ``False``): off; the threshold and band kept hidden are neither
      read nor judged;
    - a switch that is no yes or no, or a threshold or band ``cutoff_problem`` finds unusable —
      the wrong type, NaN, out of range, or a band past the floor (with its tolerance; a value
      off the form's step counts as usable): a configuration ``follow_cutoff`` reports
      ``invalid`` (never holds), with the problem for its repair issue."""

    def stored(key: str) -> Any:
        raw = data.get(key)
        return CUTOFF_DEFAULTS[key] if raw is None else raw

    on = stored(OUTDOOR_CUTOFF)
    if not isinstance(on, bool):
        # No threshold: unusable whatever else is stored, so it never holds (``invalid``).
        return CutoffConfig(on=True, threshold=None, band=None), CUTOFF_SWITCH_PROBLEM
    if not on:
        return CutoffConfig(on=False, threshold=None, band=None), None
    threshold, band = stored(OUTDOOR_CUTOFF_TEMPERATURE), stored(OUTDOOR_CUTOFF_BAND)
    problem = cutoff_problem(threshold, band)
    config = CutoffConfig(on=True, threshold=_kept_number(threshold), band=_kept_number(band))
    return config, None if problem is None else problem.value


def names_room(entry: object) -> bool:
    """W66 (S5), W67 (F7): an entry of a list of rooms that can name one: an entity ID Home
    Assistant accepts. The form's check too."""
    return isinstance(entry, str) and _ENTITY_ID.fullmatch(entry) is not None


def _stored_rooms(data: Mapping[str, Any], key: str) -> tuple[str, ...]:
    """The rooms the list ``key`` stores, sorted, each once; what cannot name a room is left out,
    and anything but a list names none. Whether the guard is on is not asked."""
    stored = data.get(key)
    if not isinstance(stored, list):
        return ()
    return tuple(sorted({entry for entry in stored if names_room(entry)}))


def stored_small_rooms(data: Mapping[str, Any]) -> tuple[str, ...]:
    """W66 (S5): the rooms stored as too small to heat alone (``_stored_rooms``)."""
    return _stored_rooms(data, VALVE_GUARD_SMALL_ROOMS)


def stored_frost_kept(data: Mapping[str, Any]) -> tuple[str, ...]:
    """W67 (F7): the rooms stored as keeping the limits near freezing (``_stored_rooms``); none:
    every room may lift them."""
    return _stored_rooms(data, VALVE_GUARD_FROST_KEPT)


def unusable_small_rooms(data: Mapping[str, Any], lists: Sequence[str] = ROOM_LISTS) -> bool:
    """W66 (S5), W67 (F7): whether one of the stored ``lists`` of rooms, both of them unless named,
    holds anything left out: it is no list, or an entry names no room. Never with the guard off,
    which reads no list."""
    if data.get(VALVE_GUARD) is not True:
        return False
    found = [stored for key in lists if (stored := data.get(key)) is not None]
    return not all(isinstance(rooms, list) and all(map(names_room, rooms)) for rooms in found)


def parse_valve_guard(data: Mapping[str, Any]) -> tuple[ValveGuardConfig | None, str | None]:
    """W61 (R9): the stored guard of open valves as control reads it, and why it cannot be used
    (``None`` where it can, or is off). Never raises, so it never leaves control out:
    - the switch missing, ``None`` or off: ``(None, None)``; the numbers, kept hidden, are neither
      read nor judged;
    - a number missing or ``None``: its default;
    - a switch that is no yes or no, or numbers ``guard_problem`` finds unusable — the wrong type,
      NaN, out of range, a stop closer than the gap to the start (a value off the form's step
      counts as usable): a configuration ``follow_guard`` reports ``invalid`` (holds nothing),
      with the problem for its repair issue;
    - W66 (S5), W67 (F7): the lists of small rooms and of rooms that keep the limits near freezing
      never make it unusable: what names no room is left out."""

    def stored(key: str) -> Any:
        raw = data.get(key)
        return GUARD_DEFAULTS[key] if raw is None else raw

    on = stored(VALVE_GUARD)
    if not isinstance(on, bool):
        # No number: unusable whatever else is stored, so it holds nothing (``invalid``).
        unusable = ValveGuardConfig(on=True, start=None, stop=None, opening_min=None, wait_min=None)
        return unusable, GUARD_SWITCH_PROBLEM
    if not on:
        return None, None
    start, stop = stored(VALVE_GUARD_START), stored(VALVE_GUARD_STOP)
    opening, wait = stored(VALVE_GUARD_OPENING_MIN), stored(VALVE_GUARD_WAIT_MIN)
    found = guard_problem(start, stop, opening, wait)
    config = ValveGuardConfig(
        on=True,
        start=_kept_number(start),
        stop=_kept_number(stop),
        opening_min=_kept_number(opening),
        wait_min=_kept_number(wait),
        small_rooms=stored_small_rooms(data),
        frost_kept=stored_frost_kept(data),
    )
    return config, None if found is None else found.value


def parse_least_pause(data: Mapping[str, Any]) -> tuple[PauseConfig | None, bool]:
    """W4 (R15): the stored least pause as control reads it, and whether it cannot be used. Never
    raises, so it never leaves control out:
    - the switch missing, ``None`` or off: ``(None, False)``; the minutes, kept hidden, are neither
      read nor judged;
    - the minutes missing or ``None``: the start value;
    - a switch that is no yes or no, or minutes ``pause_problem`` finds unusable — the wrong type,
      NaN, out of range (a value off the form's step counts as usable): a configuration
      ``follow_pause`` reports ``invalid`` (holds nothing), with the problem for its repair
      issue."""

    def stored(key: str) -> Any:
        raw = data.get(key)
        return PAUSE_DEFAULTS[key] if raw is None else raw

    on = stored(LEAST_PAUSE)
    if not isinstance(on, bool):
        # No number: unusable whatever else is stored, so it holds nothing (``invalid``).
        return PauseConfig(on=True, minutes=None), True
    if not on:
        return None, False
    minutes = stored(LEAST_PAUSE_MIN)
    return PauseConfig(on=True, minutes=_kept_number(minutes)), pause_problem(minutes)


def cutoff_controlled(options: Mapping[str, Any]) -> bool:
    """Whether the stored outdoor cut-off can act: a write path the plugin knows stored (control
    configured, switched on or not) and not monitoring only — where the form shows it (R4). A
    write path of another kind (a number, a list, "none") cannot control, so nothing is told of
    the cut-off there; ``has_control_section`` stays the wider question of a hand-back owed."""
    if not has_control_section(options) or _monitoring_only(options):
        return False
    control = options.get(CONTROL)
    path = control.get("write_path") if isinstance(control, Mapping) else None
    return isinstance(path, str) and path in {write_path.value for write_path in WritePath}


def cutoff_at_defaults(section: object) -> bool:
    """Whether a stored control section leaves the outdoor cut-off at its defaults: each key
    missing, ``None`` or equal to its default (W33-D2: the upgrade's issue goes once it does
    not). A section of another shape counts as at its defaults."""
    if not isinstance(section, Mapping):
        return True
    for key in CUTOFF_KEYS:
        raw, default = section.get(key), CUTOFF_DEFAULTS[key]
        if raw is None:
            continue
        if isinstance(default, bool) or isinstance(raw, bool):
            if raw is not default:
                return False
        elif not isinstance(raw, int | float) or raw != default:
            return False
    return True


def _yes_no(data: Mapping[str, Any], key: str) -> bool:
    """A stored yes or no; anything else — "false" as text, a number — raises ``ValueError``
    naming it, never read as true (PB-24)."""
    value = data[key]
    if not isinstance(value, bool):
        raise ValueError(f"{key}: {value!r} is not a yes or no")
    return value


def _number(raw: object) -> float | None:
    """A stored number, finite; anything else — text, a flag, nothing — ``None``."""
    if isinstance(raw, bool) or not isinstance(raw, int | float | str):
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _within(raw: object, bounds: tuple[float, float]) -> float | None:
    value = _number(raw)
    low, high = bounds
    return value if value is not None and low <= value <= high else None


def _hand_back_timeout_s(data: Mapping[str, Any]) -> float:
    """The device's own timeout of the timeout hand-back, in seconds. None stored — an entry
    from before the field, or a field the user cleared — or one outside 1 to 60 min (a hand
    edit): the shortest, 1 min, whatever the device file suggests (T6) — a release is then
    judged no later than any device lets go, so "hand-back failed" comes rather too early than
    too late (decision 5 of 0.2.3; provisional, K4). One outside the bounds is logged."""
    raw = data.get("hand_back_timeout_min")
    minutes = _within(raw, HAND_BACK_TIMEOUT_MIN)
    if minutes is None:
        if raw not in (None, "") and data.get("hand_back") == HandBack.TIMEOUT:
            _LOGGER.warning(
                "The device's timeout of %r min is outside 1 to 60 min: read as 1 min", raw
            )
        return DEVICE_TIMEOUT_DEFAULT_S
    return minutes * MINUTE


# I23.5: a device's timeout stored as something that is not a number — text (even text holding
# a number: a hand edit, not what the form writes), a flag, NaN, a list.
UNREADABLE_TIMEOUT = "unreadable"


def stored_timeout_min(raw: object) -> float | str | None:
    """The device's timeout as stored, in minutes, raw (I23.5): a finite number as the form
    writes it — never a flag, never text —, whatever its range; ``None`` where nothing is stored
    or the field is empty; ``UNREADABLE_TIMEOUT`` for anything else, text holding a number
    included (the cautious reading: no carry, the hand-back as before)."""
    if raw is None or raw == "":
        return None
    if isinstance(raw, bool) or not isinstance(raw, int | float) or not math.isfinite(raw):
        return UNREADABLE_TIMEOUT
    return float(raw)


def _mapping(data: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    """A stored part of the control section that is a mapping (the curve, the reactions); none
    stored, an empty one; another shape raises ``ValueError`` naming it (PB-06)."""
    value = data.get(key) or {}
    if not isinstance(value, Mapping):
        raise ValueError(f"{key}: {value!r} is not a section")
    return value


def with_correction_answer(section: Any) -> Any:
    """G11 B (minor version 7): the comfort correction "off" where a section stored no answer —
    what it ran with, its default since K4.1."""
    if (
        isinstance(section, Mapping)
        and section.get("write_path")
        and "comfort_correction" not in section
    ):
        return {**section, "comfort_correction": False}
    return section


def without_vt_settings(section: Any) -> Any:
    """I12 (minor version 22): the plugin's own demand settings are gone — VT's central boiler
    has its own thresholds and activation delay."""
    if isinstance(section, Mapping) and any(key in section for key in VT_SETTINGS_MOVED):
        return {key: value for key, value in section.items() if key not in VT_SETTINGS_MOVED}
    return section


def without_learning_pauses(section: Any) -> Any:
    """I12.9 (minor version 23): the learning pauses are gone — pausing a zone's learning is the
    user's (SmartPI 1.0's "heating unavailable" input, or an automation)."""
    if isinstance(section, Mapping) and LEARNING_PAUSES_REMOVED in section:
        return {key: value for key, value in section.items() if key != LEARNING_PAUSES_REMOVED}
    return section


def without_frost(section: Any) -> Any:
    """I12.10 (minor version 24): the frost settings are gone — frost protection is VT's."""
    if isinstance(section, Mapping) and any(key in section for key in FROST_REMOVED):
        return {key: value for key, value in section.items() if key not in FROST_REMOVED}
    return section


def vt_settings_set(section: Any) -> dict[str, str]:
    """I12: the demand settings a section held that VT's central boiler must now be given — a
    power or opening threshold, a count above 1, an activation delay above 0 — each as stored,
    for the repair issue that says so; the others "-". Empty where none was set."""
    if not isinstance(section, Mapping):
        return {}
    count = _number(section.get("count_threshold"))
    power = _number(section.get("power_threshold_kw"))
    opening = _number(section.get("opening_threshold"))
    delay = _number(section.get("activation_delay_s"))
    found = {
        "count": count if count is not None and count > 1 else None,
        "power": power if power is not None and power > 0 else None,
        "opening": opening if opening is not None and opening > 0 else None,
        "delay": delay if delay is not None and delay > 0 else None,
    }
    if all(value is None for value in found.values()):
        return {}
    return {key: "-" if value is None else f"{value:g}" for key, value in found.items()}


def vt_helper_valid(entity: object) -> bool:
    """I12: a helper for VT's central boiler is picked and is an ``input_boolean``."""
    if not isinstance(entity, str):
        return False
    domain, _, name = entity.partition(".")
    return domain == VT_HELPER_DOMAIN and bool(name)


def with_room_mode(section: Any) -> Any:
    """G11 D (minor version 8): the curve's room temperature "Manual" where a section's curve
    stored no mode — the value entered, as it ran; a section without a curve gets Auto once
    one is entered."""
    if not isinstance(section, Mapping) or not section.get("write_path"):
        return section
    curve = section.get("curve")
    if not isinstance(curve, Mapping) or ROOM_MODE in curve:
        return section
    return {**section, "curve": {**curve, ROOM_MODE: RoomMode.MANUAL.value}}


def without_correction_range(section: Any) -> Any:
    """I8 (decision B6, minor version 12): the curve's "correction range" is gone; the comfort
    correction's own limit is the only bound above the curve. A stored range narrower than that
    limit bound the correction before, so it becomes the limit — of two values, the cautious
    one; a range below the limit's smallest value let no correction through, so the correction
    is switched off. A range that is no number is dropped; a limit that is none stays for the
    parser to refuse."""
    if not isinstance(section, Mapping) or "ceiling_band" not in section:
        return section
    result = {key: value for key, value in section.items() if key != "ceiling_band"}
    band = _plain_number(section["ceiling_band"])
    if band is None:
        return result
    stored = section.get("comfort_correction_max_k")
    limit = (
        CONTROL_DEFAULTS["comfort_correction_max_k"]
        if stored in (None, "")
        else _plain_number(stored)
    )
    if limit is None:
        return result
    if band < CONTROL_BOUNDS["comfort_correction_max_k"][0]:
        result["comfort_correction"] = False
    elif band < limit:
        result["comfort_correction_max_k"] = band
    return result


def _plain_number(value: Any) -> float | None:
    """A finite number as stored by a form; anything else ``None``."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if math.isfinite(value) else None


def with_interface_topics(section: Any, boiler: Any) -> Any:
    """I8.4b: the OTGW firmware's topics are stored once, with the connection (the boiler
    section), for the repeats and the writes alike; a control section writing over MQTT reads
    them from there — topics of its own (a hand edit) are taken first."""
    if (
        not isinstance(section, Mapping)
        or section.get("write_path") != WritePath.OTGW_MQTT.value
        or not isinstance(boiler, Mapping)
    ):
        return section
    found = {k: boiler[k] for k in MQTT_TOPIC_KEYS if boiler.get(k) and not section.get(k)}
    return {**section, **found} if found else section


# The write paths that read their writes back from the boiler (the relay is its own read-back).
READ_BACK_PATHS = frozenset(
    {WritePath.ENTITY.value, WritePath.OPENTHERM_GW.value, WritePath.OTGW_MQTT.value}
)


def with_read_backs(section: Any, signals: Any) -> Any:
    """I8.5b: the read-backs are boiler signals (``READ_BACK_SIGNALS``, decision D3); a control
    section writing water temperatures reads them from there — read-backs of its own (a hand
    edit) are taken first."""
    if (
        not isinstance(section, Mapping)
        or section.get("write_path") not in READ_BACK_PATHS
        or not isinstance(signals, Mapping)
    ):
        return section
    found = {
        key: signals[signal]
        for signal, key in READ_BACK_SIGNALS.items()
        if signals.get(signal) and not section.get(key)
    }
    return {**section, **found} if found else section


def with_boiler_inputs(section: Any, boiler: Any, signals: Any) -> Any:
    """A control section as control runs it: the connection's MQTT topics (I8.4b) and the
    signals' read-backs (I8.5b) in it, each where the section has none of its own."""
    return with_read_backs(with_interface_topics(section, boiler), signals)


def section_as_migrated(section: Any, exponent: float = EXPONENT_BEFORE_DEFAULT) -> Any:
    """A control section as this version's entry migrations leave one (G11 B and D, I8 B6, F2,
    I12's demand settings, learning pauses and frost settings gone, I14.3's modulation cap gone,
    I14.11's curve as its slope and shift, ``exponent`` the one ``exponent_before`` gives, the
    return by itself gone).
    The entry migration writes each into the options; the options a stored session took the
    boiler with (``taken_with``), which no migration reaches, are read through them, so a
    restart after the update compares like with like. The highest water temperature left the
    section for the circuit's, which the restore's limits apply as they are now (PB-11)."""
    section = without_correction_range(with_room_mode(with_correction_answer(section)))
    section = without_frost(without_learning_pauses(without_vt_settings(section)))
    section = with_slope_curve(without_modulation_cap(section), exponent=exponent)
    section = without_return(section)
    if isinstance(section, Mapping) and HARD_MAX_FROM_BEFORE in section:
        return {key: value for key, value in section.items() if key != HARD_MAX_FROM_BEFORE}
    return section


def without_modulation_cap(section: Any) -> Any:
    """I14.3 (minor version 26): a control section without the cap's tick and value. The cap's
    entity (``modulation_cap_entity``) stays, as the migration left it in the options: nothing
    reads it since W18, and both sides of the restore's comparison keep it alike."""
    if not isinstance(section, Mapping):
        return section
    return {key: value for key, value in section.items() if key not in MODULATION_CAP_REMOVED}


def without_return(section: Any) -> Any:
    """Minor version 36 (the owner, 2026-12-25): a control section without the two options of the
    return by itself after another controller; one of another shape is left as it is."""
    if isinstance(section, Mapping) and any(key in section for key in RETURN_REMOVED):
        return {key: value for key, value in section.items() if key not in RETURN_REMOVED}
    return section


def exponent_before(circuits: Sequence[Circuit], zones: Sequence[Zone]) -> float:
    """The exponent an earlier version's curve ran with where the user entered none (I12.17),
    from the stored circuits and the rooms their emitter lists name: the lowest of the emitters
    on the circuit the curve served (``curve_circuit``) — underfloor 1.1, radiators 1.3,
    convectors 1.4. With one circuit every room VT hands over is its, and a room no list names
    is a radiator; with several, only the rooms the circuit lists. 1.3 with none."""
    circuit = _curve_circuit_of(circuits)
    if circuit is None:
        return EXPONENT_BEFORE_DEFAULT
    emitters = {z.emitter for z in zones if z.circuit_id == circuit.circuit_id}
    if len(circuits) == 1:
        emitters.add(EmitterType.RADIATOR)
    return min((EXPONENT_BY_EMITTER[e] for e in emitters), default=EXPONENT_BEFORE_DEFAULT)


def curve_as_slope(
    curve: Any, params: Mapping[str, Any], exponent: float = EXPONENT_BEFORE_DEFAULT
) -> dict[str, float]:
    """I14.11: an earlier version's curve section as its slope and shift — fitted over its
    heating range (``core.curve.fit_slope_shift``), so the water stays as it was at the upgrade
    but for that fit, and never colder on the coldest days (F26). Its design outdoor
    temperature the curve's own, else the building's
    (``params``), else −15 °C; its room temperature as stored, else 20 °C (Auto followed the
    rooms' setpoints at run time: the stored value is the nearest the migration knows); its
    exponent as entered, else ``exponent`` — the one its rooms gave it (``exponent_before``);
    its offset, else none. A curve with no design flow, or one that cannot be read, gives nothing:
    the default slope is then stored (I14.12, minor version 29). One already a slope and shift
    stays as it is."""
    if not isinstance(curve, Mapping):
        return {}
    if curve.get("slope") is not None:
        return {key: curve[key] for key in ("slope", "shift") if key in curve}
    design_flow = curve.get("design_flow")
    if isinstance(design_flow, bool) or not isinstance(design_flow, int | float):
        return {}

    def number(raw: Any, default: float) -> float:
        if isinstance(raw, bool) or not isinstance(raw, int | float):
            return default
        return float(raw)

    try:
        old = HeatingCurve(
            design_outdoor=number(curve.get("design_outdoor", params.get("design_outdoor")), -15.0),
            design_flow=float(design_flow),
            room=number(curve.get("room"), 20.0),
            exponent=number(curve.get("exponent"), exponent),
            offset=number(curve.get("offset"), 0.0),
        )
    except ValueError:
        return {}
    slope, shift = fit_slope_shift(old)
    return {"slope": slope, "shift": shift}


def with_slope_curve(
    section: Any,
    params: Mapping[str, Any] | None = None,
    exponent: float = EXPONENT_BEFORE_DEFAULT,
) -> Any:
    """I14.11 (minor version 28): a control section with its curve as its slope and shift
    (``curve_as_slope``), and without the fallback setpoint, which has no field now."""
    if not isinstance(section, Mapping):
        return section
    found = {key: value for key, value in section.items() if key != "fallback_setpoint"}
    if "curve" in section:
        found["curve"] = curve_as_slope(section["curve"], params or {}, exponent)
    return found


# I8 (decision F2): the curve's highest water temperature, merged into the circuit's — stored in
# the control section before minor version 19.
HARD_MAX_FROM_BEFORE = "hard_max"


def _curve_cap(data: Mapping[str, Any]) -> float:
    """The cap of the control section's own (I8, decision F2): none since the highest water
    temperature became the circuit's — the circuit's cap, its default where it gives none,
    applies — so the bounds' top; one the section still holds (a hand edit) is taken, within
    its bounds, as it was."""
    if data.get(HARD_MAX_FROM_BEFORE) is not None:
        return _required(data, HARD_MAX_FROM_BEFORE)
    return CONTROL_BOUNDS[HARD_MAX_FROM_BEFORE][1]


class RoomMode(StrEnum):
    """The curve's room temperature (G11 D) as an earlier version stored it; gone since I14.11
    (the curve has a fixed 20 °C reference) — read only by the entry migrations."""

    AUTO = "auto"  # the warmest setpoint among the zones that heat, at most 23 °C
    MANUAL = "manual"  # the value entered


ROOM_MODE = "room_mode"
ROOM_EXCLUDED = "room_excluded"  # the zones Auto leaves out


def parse_relay(data: Mapping[str, Any]) -> RelayOptions:
    """The relay's answers, each unanswered one with its cautious default (R3). A choice this
    version does not know raises ``ValueError`` (P-70); hand-edited numbers outside their range
    are read cautiously: a declared timer without a valid length as "I don't know" — one given
    outside 10–120 min (below 10, K4.2) logged — a repeat interval outside 10–300 s as 300 s, a
    power threshold outside 10–10000 W as none."""
    value = {**RELAY_DEFAULTS, **{k: v for k, v in data.items() if v not in (None, "")}}
    timer = RelayTimer(value["relay_off_timer"])
    raw_min = data.get("relay_off_timer_min")
    timer_min = _within(raw_min, RELAY_TIMER_MIN)
    if timer is RelayTimer.MINUTES and timer_min is None and raw_min not in (None, ""):
        _LOGGER.warning(
            "The declared relay switch-off timer of %r min is outside 10 to 120 min: read as "
            "unknown — 'on' repeated, and its switch-offs counted toward stepping aside",
            raw_min,
        )
    if timer is not RelayTimer.MINUTES or timer_min is None:
        timer = RelayTimer.UNKNOWN if timer is RelayTimer.MINUTES else timer
        timer_min = None
    repeat = _within(data.get("relay_repeat_s"), (REPEAT_MIN_S, REPEAT_MAX_S))
    return RelayOptions(
        entity=data.get("relay_entity") or None,
        reports=RelayReports(value["relay_reports_state"]),
        power_on=RelayPowerOn(value["relay_power_on_state"]),
        timer=timer,
        timer_min=timer_min,
        repeat_s=REPEAT_DEFAULT_S if repeat is None else repeat,
        rest=RelayRest(value["relay_rest_state"]),
        heats_above_w=_within(data.get("boiler_heats_above_w"), RELAY_HEATS_ABOVE_W),
        separate_contact=data.get("relay_is_separate_contact") is True,
    )


def parse_thermostat_kind(raw: object) -> ThermostatKind | None:
    """A stored answer to the thermostat-terminals question; ``None`` for no answer or one this
    version cannot read — never an exception: such an entry is blocked and asked again."""
    if not isinstance(raw, str):
        return None
    try:
        return ThermostatKind(raw)
    except ValueError:
        return None


def curve_circuit(installation: Installation) -> Circuit | None:
    """The circuit the curve serves (I8, decision F6): the one fed straight from the boiler —
    else, with none, the first, as before."""
    return _curve_circuit_of(installation.circuits)


def _curve_circuit_of(circuits: Sequence[Circuit]) -> Circuit | None:
    direct = [c for c in circuits if c.control is CircuitControl.UNMIXED_SHARED]
    return direct[0] if direct else (circuits[0] if circuits else None)


def curve_emitters(installation: Installation) -> frozenset[EmitterType]:
    """The emitters of the rooms the curve serves: of every circuit fed straight from the boiler
    that takes it (W32), of its rooms those that do (``_straight_on_main_curve``); with none
    such, those of ``curve_circuit``; none without a circuit."""
    served = _straight_on_main_curve(installation)
    if served:
        return frozenset(
            zone.emitter
            for zone in installation.zones
            if zone.zone_id in served.get(zone.circuit_id, ())
        )
    circuit = curve_circuit(installation)
    return installation.emitters_in(circuit.circuit_id) if circuit is not None else frozenset()


def with_default_slope(
    section: Mapping[str, Any], emitters: Collection[EmitterType]
) -> dict[str, Any]:
    """I14.12 (the owner's decision of 2026-11-30): a control section that sets the water — a
    write path, not the relay's — and holds no slope gets the default one its curve's rooms give
    (``core.curve.default_slope``: 0.5 where all are underfloor, else 1.2), with the shift it
    holds, else 0. Stored once — at the save that first leaves such a section, or the entry
    migration —, so a later change of the rooms never moves the water. A slope held stays."""
    result = dict(section)
    path = section.get("write_path")
    if not path or path == WritePath.RELAY.value:
        return result
    raw = section.get("curve")
    curve = dict(raw) if isinstance(raw, Mapping) else {}
    if curve.get("slope") not in (None, ""):
        return result
    result["curve"] = {
        "slope": default_slope(emitters),
        "shift": curve.get("shift", CURVE_DEFAULTS["shift"]),
    }
    return result


def with_rooms_curve(control: ControlOptions, installation: Installation) -> ControlOptions:
    """The control options with what the curve reads from the rooms VT hands over now —
    ``installation`` as ``Installation.with_rooms`` gives it, where with one circuit a room on no
    emitter list is a radiator. I13.8, I28.2: the house's outdoor mean's time constant, 12 hours
    with an underfloor room anywhere in the house (``house_emitters``). Unchanged where the house
    has no room now: it then stays as configured rather than jump. The rooms no longer bend the
    curve (I14.11)."""
    if not control.configured or not installation.zones:
        return control
    config = control.loop.control
    time_constant = outdoor_time_constant(house_emitters(installation))
    if config.outdoor_time_constant_s == time_constant:
        return control
    now = replace(config, outdoor_time_constant_s=time_constant)
    return replace(control, loop=replace(control.loop, control=now))


def house_emitters(installation: Installation) -> frozenset[EmitterType]:
    """I28.2: the emitters of every room of the house, on every circuit — the house's outdoor
    mean is one, for every curve (``core.curve.outdoor_time_constant``)."""
    return frozenset(zone.emitter for zone in installation.zones)


def mixing_margin_short(control: ControlOptions) -> list[tuple[str, float, float, float]]:
    """I28 (the literature: Wolf's mixer module asks the boiler's maximum to be at least the
    mixed circuit's maximum plus its boost and the boiler's own margin, HG08 ≥ MI02 + MI03 +
    HG01): each mixed circuit whose highest water plus its excess is above the cap of the
    boiler's water — the boiler's maximum, the straight circuit's or the curve's highest —, as
    (the circuit, its maximum, that need, the cap). A warning, not a blocker: on the coldest days
    that circuit may stay short."""
    config = control.loop.control
    cap = install_cap(config.limits, config.circuit_max, config.boiler_max)
    return [
        (m.circuit_id, m.maximum, m.maximum + m.excess, cap)
        for m in config.mixing
        if m.maximum + m.excess > cap + 1e-9
    ]


def mixing_circuit(circuit: Circuit, installation: Installation) -> MixingCircuit | None:
    """I28.1: a circuit behind a mixing valve the plugin runs, as control reads it — ``None``
    where a setting it needs is missing: its highest water temperature, what its water follows
    and the fixed temperature for a fixed one, its drive. A curve without a slope stored (a hand
    edit) runs on the slope its rooms give (``core.curve.default_slope``: the underfloor one where
    all are underfloor, else the radiators'), with no shift. Its
    curve reads the house's one effective outdoor temperature (I28.2). W32: the boiler's excess
    before its mixer is the circuit's, else its kind's first value (``core.mixing.excess_of``)."""
    if circuit.control is not CircuitControl.MIXING_VALVE:
        return None
    excess = excess_of(circuit)
    maximum, mode, drive = circuit.max_flow, circuit.mixing_target, circuit.mixing_drive
    if maximum is None or mode is None or drive is None:
        return None
    if mode is MixingTarget.FIXED and circuit.mixing_temperature is None:
        return None
    slope = circuit.mixing_slope
    curve = curve_of(
        default_slope(installation.emitters_in(circuit.circuit_id)) if slope is None else slope,
        0.0 if circuit.mixing_shift is None else circuit.mixing_shift,
    )
    cid = circuit.circuit_id
    return MixingCircuit(
        cid,
        maximum,
        mode,
        circuit.mixing_temperature if mode is MixingTarget.FIXED else None,
        curve if mode is MixingTarget.CURVE else None,
        drive,
        frozenset(z.zone_id for z in installation.zones_in(cid)),
        every_room=installation.every_room,
        excess=EXCESS_DEFAULT_K if excess is None else excess,
    )


# --- W32: water of a circuit's own, and of the floor rooms on a straight one they share ---------

# The answers that take a circuit, or its floor rooms, off the main curve.
_OWN_WATER = frozenset({WaterChoice.CURVE, WaterChoice.FIXED})


def floor_group(circuit_id: str) -> str:
    """The group of the floor rooms that share a straight circuit and have their own water."""
    return f"{circuit_id}:floor"


def _own_floor(circuit: Circuit, installation: Installation) -> frozenset[str]:
    """A straight circuit's floor rooms where the user gave them water of their own; none where
    they take their circuit's."""
    return installation.floor_rooms(circuit) if circuit.floor_choice in _OWN_WATER else frozenset()


def _main_floor(circuit: Circuit, installation: Installation) -> frozenset[str]:
    """A straight circuit's floor rooms the user left on the main curve while the circuit has
    water of its own: they are the main curve's, though their circuit is not."""
    if circuit.floor_choice is not WaterChoice.MAIN or circuit.water_choice not in _OWN_WATER:
        return frozenset()
    return installation.floor_rooms(circuit)


def _straight_on_main_curve(installation: Installation) -> dict[str, frozenset[str]]:
    """The circuits fed straight from the boiler that the main curve serves, each with its rooms
    that take it: without its floor rooms where those have water of their own, and those alone
    where only they are left on it."""
    found: dict[str, frozenset[str]] = {}
    for circuit in installation.circuits:
        cid = circuit.circuit_id
        if circuit.control is not CircuitControl.UNMIXED_SHARED:
            continue
        if circuit.water_choice not in _OWN_WATER:
            rooms = frozenset(zone.zone_id for zone in installation.zones_in(cid))
            found[cid] = rooms - _own_floor(circuit, installation)
        elif floor := _main_floor(circuit, installation):
            found[cid] = floor
    return found


def water_answered(circuit: Circuit) -> bool:
    """Whether the user said what a circuit's water is, so that it is a group of its own: a
    straight one or one behind a fixed valve by water of its own — on the main curve its rooms are
    the main group's; one of other automation by both its answers, the mixer and the water, the
    main curve too: its own entity asks for that water. Answered by half, it works as before. One
    the boiler mixes (R6.3) by the choice of its water, the main curve too: that water is written
    to it apart."""
    if circuit.control is CircuitControl.SEPARATE:
        return circuit.has_mixer is not None and circuit.water_choice is not None
    if circuit.control is CircuitControl.THROUGH_BOILER:
        return circuit.water_choice is not None
    return (
        circuit.control in (CircuitControl.UNMIXED_SHARED, CircuitControl.PASSIVE_FIXED)
        and circuit.water_choice in _OWN_WATER
    )


def _floor_without_water(circuit: Circuit, installation: Installation) -> bool:
    """R2: a floor on a circuit of other automation, once the user said whether it has a mixer and
    what its water is (``water_answered``), needs water of its own: it asks through an entity, and
    would get the radiators' water. So does a floor on a circuit the boiler mixes (R6.3), marked
    in VT's rooms or only said by the user."""
    marked = EmitterType.UNDERFLOOR in installation.emitters_in(circuit.circuit_id)
    if circuit.control is CircuitControl.THROUGH_BOILER:
        floor = installation.unmixed_underfloor(circuit) is True
        return floor and circuit.water_choice not in _OWN_WATER
    if circuit.control is not CircuitControl.SEPARATE or not water_answered(circuit):
        return False
    floor = marked or installation.unmixed_underfloor(circuit) is True
    return floor and circuit.water_choice not in _OWN_WATER


def _group(
    group_id: str,
    choice: WaterChoice | None,
    slope: float | None,
    shift: float | None,
    temperature: float | None,
    zones: frozenset[str],
    highest: float | None,
    mixer: Mixer = Mixer.NONE,
    excess: float | None = None,
    *,
    rest: bool = False,
    own_setpoint: bool = False,
) -> WaterGroup | None:
    """A group by the settings; ``None`` where its choice lacks its slope or its temperature."""
    if choice is None:
        return None
    curve = None
    if choice is WaterChoice.CURVE:
        if slope is None:
            return None
        curve = curve_of(slope, 0.0 if shift is None else shift)
    if choice is WaterChoice.FIXED and temperature is None:
        return None
    return WaterGroup(
        group_id,
        zones,
        choice,
        temperature if choice is WaterChoice.FIXED else None,
        curve,
        mixer,
        EXCESS_DEFAULT_K if excess is None else excess,
        highest,
        rest=rest,
        own_setpoint=own_setpoint,
    )


def own_water(
    installation: Installation, second: SecondDevice | None = None
) -> tuple[tuple[WaterGroup, ...], tuple[str, ...]]:
    """W32: the groups of ``core.water`` the settings make beside the main curve's and the mixing
    valves' — each circuit the user gave water of its own or, of other automation, answered for,
    and the floor rooms on a straight circuit they share —, and the circuits that chose without
    saying what (control is then refused). Without a choice there is none, whatever else is
    stored. ``highest``: a fixed valve's setting, else the circuit's highest water; the excess is
    that of its mixer. A circuit the boiler mixes says what its water is, or it is one of the
    latter; ``second``: through what it is set — over ESPHome its water is a value of its own."""
    groups: list[WaterGroup] = []
    incomplete: list[str] = []
    for circuit in installation.circuits:
        cid = circuit.circuit_id
        floor = _own_floor(circuit, installation)
        built: list[WaterGroup | None] = []
        through = circuit.control is CircuitControl.THROUGH_BOILER
        if water_answered(circuit) or through:
            fixed_valve = circuit.control is CircuitControl.PASSIVE_FIXED
            mixer = Mixer.NONE if circuit.unmixed else Mixer.MOTOR
            if through:
                mixer = Mixer.BOILER
            built.append(
                _group(
                    circuit_group(cid),
                    circuit.water_choice,
                    circuit.water_slope,
                    circuit.water_shift,
                    circuit.water_temperature,
                    frozenset(z.zone_id for z in installation.zones_in(cid))
                    - floor
                    - _main_floor(circuit, installation),
                    circuit.fixed_temperature if fixed_valve else circuit.max_flow,
                    Mixer.FIXED_VALVE if fixed_valve else mixer,
                    excess_of(circuit),
                    rest=installation.every_room,
                    own_setpoint=through and second is SecondDevice.ESPHOME,
                )
            )
        if floor:
            built.append(
                _group(
                    floor_group(cid),
                    circuit.floor_choice,
                    circuit.floor_slope,
                    circuit.floor_shift,
                    circuit.floor_temperature,
                    floor,
                    circuit.max_flow,
                )
            )
        if None in built or _floor_without_water(circuit, installation):
            incomplete.append(cid)
        groups.extend(group for group in built if group is not None)
    return tuple(groups), tuple(incomplete)


def water_fall_applies(installation: Installation, second: SecondDevice | None) -> bool:
    """W55: whether the fall's own rate (``FALL_RATE``) means anything: someone beside the main
    curve's rooms needs of the boiler's water — a circuit behind a mixing valve the plugin runs, or
    a group of ``own_water`` but one whose water is a value of its own (over ESPHome). The form
    shows the field and control reads it by this one rule; on the relay neither does."""
    return any(c.control is CircuitControl.MIXING_VALVE for c in installation.circuits) or any(
        not group.own_setpoint for group in own_water(installation, second)[0]
    )


# What the entities of a circuit the boiler mixes may be (the form's filters, checked again here).
SECOND_SETPOINT_DOMAINS = ("number", "input_number")
SECOND_SWITCH_DOMAINS = ("switch", "input_boolean")
SECOND_STATE_DOMAINS = ("binary_sensor", "input_boolean", "switch")


def through_boiler(installation: Installation) -> tuple[Circuit, ...]:
    """W32: the circuits the boiler mixes itself; control sets one."""
    return tuple(c for c in installation.circuits if c.control is CircuitControl.THROUGH_BOILER)


def second_device(connection: str | None, path: WritePath | None) -> SecondDevice | None:
    """W32 (R6.3): what sets a circuit the boiler mixes on this connection; ``None``: nothing
    does."""
    if path is not WritePath.ENTITY:
        return None
    if connection == Connection.ESPHOME:
        return SecondDevice.ESPHOME
    return SecondDevice.EMS_ESP if connection == Connection.EMS_ESP else None


def _second_entities_fit(circuit: Circuit, device: SecondDevice) -> bool:
    """Every entity the device needs is given, of a kind that can do it, and none is given twice —
    but a number that reads itself back."""

    def of(entity: str | None, domains: tuple[str, ...]) -> bool:
        return entity is not None and entity.split(".", 1)[0] in domains

    if not of(circuit.second_setpoint, SECOND_SETPOINT_DOMAINS):
        return False
    if not of(circuit.second_switch, SECOND_SWITCH_DOMAINS):
        return False
    if device is SecondDevice.EMS_ESP:
        return True
    says = (circuit.second_present, circuit.second_active)
    if not all(of(entity, SECOND_STATE_DOMAINS) for entity in says):
        return False
    named = {circuit.second_setpoint, circuit.second_switch, *says}
    others = {circuit.second_switch, *says}
    return len(named) == 4 and circuit.second_read_back not in others


def second_options(
    installation: Installation, connection: str | None, path: WritePath | None
) -> SecondOptions | None:
    """W32 (R6.3): the circuit the boiler mixes as control sets it; ``None`` where there is none,
    or it lacks something (``second_blockers`` says what)."""
    circuits = through_boiler(installation)
    device = second_device(connection, path)
    if len(circuits) != 1 or device is None or not _second_entities_fit(circuits[0], device):
        return None
    circuit = circuits[0]
    assert circuit.second_setpoint is not None
    assert circuit.second_switch is not None
    own = device is SecondDevice.ESPHOME
    if not own and circuit.boiler_controls is not False:
        return None
    return SecondOptions(
        circuit.circuit_id,
        device,
        circuit.second_setpoint,
        circuit.second_switch,
        present=circuit.second_present if own else None,
        active=circuit.second_active if own else None,
        read_back=circuit.second_read_back if own else None,
        maximum=circuit.max_flow,
        pump_with_setpoint=circuit.second_pump_with_setpoint,
    )


def _main_curve_rooms(installation: Installation, groups: Sequence[WaterGroup]) -> frozenset[str]:
    """The rooms listed on a circuit that takes the main curve: not behind a mixing valve the
    plugin runs, nor of ``groups`` — with the floor rooms left on it while their circuit has water
    of its own (``_main_floor``). A room on two circuits is of both."""
    own = {group.group_id: group.zones for group in groups}
    found: set[str] = set()
    for circuit in installation.circuits:
        if circuit_group(circuit.circuit_id) in own:
            found |= _main_floor(circuit, installation)
        elif circuit.control is not CircuitControl.MIXING_VALVE:
            rooms = {zone.zone_id for zone in installation.zones_in(circuit.circuit_id)}
            found |= rooms.difference(own.get(floor_group(circuit.circuit_id), ()))
    return frozenset(found)


def _mixing_of(
    installation: Installation, sensors: Mapping[str, str], drives: Mapping[str, str]
) -> tuple[tuple[MixingOptions, ...], tuple[MixingCircuit, ...]]:
    """I28.1: the mixing circuits' options and those complete as control reads them."""
    options: list[MixingOptions] = []
    circuits: list[MixingCircuit] = []
    for circuit in installation.circuits:
        built = mixing_circuit(circuit, installation)
        cid = circuit.circuit_id
        if circuit.control is not CircuitControl.MIXING_VALVE:
            continue
        sensor, entity = sensors.get(cid), drives.get(cid)
        complete = built is not None and bool(sensor) and bool(entity)
        floor = EmitterType.UNDERFLOOR in installation.emitters_in(cid)
        options.append(
            MixingOptions(
                cid,
                sensor,
                circuit.mixing_drive,
                entity,
                complete,
                limiter_missing=floor and not circuit.floor_limiter,
            )
        )
        if built is not None and complete:
            circuits.append(built)
    return tuple(options), tuple(circuits)


def probe_allowed(connection: str | None, path: WritePath, data: Mapping[str, Any]) -> bool:
    """W32 (Q2, point 9): whether a setpoint read-back steadily warmer than asked may be probed:
    only where the read-back is the boiler's own report, not an echo of what it was sent. EMS-ESP,
    whose entity written to is itself that report; the boiler's own module and another entity the
    user picks, with a read-back of their own. Never over ESPHome, a gateway or a relay, for a
    connection added later, or for an entry that stored none."""
    read_back = data.get("confirmed_entity")
    if path is not WritePath.ENTITY or connection is None or not read_back:
        return False
    if connection == Connection.EMS_ESP:
        return True
    route = ROUTE_ALIASES.get(connection, connection)
    return route == Connection.OTHER_ENTITY and read_back != data.get("setpoint_entity")


def parse_control(
    data: Mapping[str, Any] | None,
    installation: Installation,
    boiler_max: float | None,
    *,
    connection: str | None = None,
    control_mode: ControlMode | None = None,
    requests: Collection[str] = (),
    ways: Collection[str] = (),
    lowest_water: LowestWaterRule | None = None,
    mixing_sensors: Mapping[str, str] | None = None,
    mixing_drives: Mapping[str, str] | None = None,
) -> ControlOptions:
    """The control options; an empty section means control is not configured. ``connection``,
    ``control_mode``: the setup's first answers (I6), ``None`` for an entry made before them.
    ``lowest_water``: what the lowest water temperature rests on — the boiler's technology, a
    condensing boiler's where not given; where none is stored, its default; where it has none,
    or a stored one was not entered for a low-temperature or standard boiler, control is
    blocked (``lowest_water_from_manual``) and the condensing default stands in, unused but by
    an owed hand-back's first part.
    The curve is its slope and shift (I14.11). Every save and the entry migration store a slope
    (I14.12, ``with_default_slope``); a section that reaches the parser without one (a hand
    edit) runs on the default its curve's rooms give, as a save would store it.
    I28.1: ``mixing_sensors`` and ``mixing_drives``: each circuit's own flow sensor and each mixing
    circuit's drive entity, by circuit."""
    data = data or {}
    if not data.get("write_path"):
        return ControlOptions(connection=connection, control_mode=control_mode)
    path = WritePath(data["write_path"])
    curve_data = _mapping(data, "curve")
    curve_value = {**CURVE_DEFAULTS, **curve_data}
    slope = _checked(curve_value, "slope", CURVE_BOUNDS)
    shift = _required(curve_value, "shift", CURVE_BOUNDS)
    if slope is None:
        slope = default_slope(curve_emitters(installation))
    curve = curve_of(slope, shift)
    value = {**CONTROL_DEFAULTS, **{k: v for k, v in data.items() if v is not None}}
    relay = parse_relay(data) if path is WritePath.RELAY else RelayOptions()
    on_off = path is WritePath.RELAY
    safety = safety_for(connection, path)
    writing = writing_for(connection, path)
    if on_off:
        # Nothing is written but the relay: no write type to declare.
        write_type = ch_write_type = WriteType.UNKNOWN
    elif path in OTGW_PATHS:
        # The gateway writer's own (T7: from its device file, whose check keeps them so, else
        # ``PATH_WRITING``): CS lapses unless repeated within a minute; the PIC keeps CH= until
        # CH=1 or a reset — held, not stored, so the heating switch stays in use (X6). Stored
        # write types are the entity path's: never taken here.
        write_type = writing.write_type
        ch_write_type = writing.ch_write_type
    else:
        # A type the connection's device file fixes wins over the one stored (T5): the form never
        # asks it, so one stored under another connection would run on (J4's N9: EMS-ESP's
        # lapsing setpoint run as held).
        fixed = connection_fixed_write_types(connection)
        write_type, ch_write_type = (
            fixed[key] if key in fixed else WriteType(data.get(key, WriteType.UNKNOWN))
            for key in ("write_type", "ch_write_type")
        )
    # How "off" is written (T6): with the gateway's flag, or a heating switch picked and declared
    # expiring or held — else as a low setpoint.
    switches = safety.off_method == GATEWAY_FLAG or (
        bool(data.get("ch_entity")) and ch_write_type in WRITABLE_TYPES
    )
    # The user's answer of 2026-10-12: the circuits fed straight from the boiler cap its water —
    # each its highest water temperature, the default where empty, the default where there is
    # none; one behind a mixer or a fixed valve is guarded by it. W32 (R4.4): so does one of other
    # automation the user said has no mixer — without a floor only by a value entered, never by the
    # default, which would cap the whole house unasked. A fixed valve sets no lower bound: the
    # boiler follows its curve, the valve standing open while the water is at or below its setting
    # (the user's decision of 2026-10-14, replacing S-42's setting plus 5 K) — unless the user gave
    # it water of its own, which has the excess before the valve (W32).
    default_max = float(CONTROL_DEFAULTS["hard_max"])
    circuit_max = min(
        (
            c.max_flow if c.max_flow is not None else default_max
            for c in installation.circuits
            if c.unmixed
            and (
                c.control is CircuitControl.UNMIXED_SHARED
                or c.max_flow is not None
                or installation.unmixed_underfloor(c) is not False
            )
        ),
        default=default_max,
    )
    # W32: the groups with water of their own — none on the relay, which sets no water.
    groups = () if on_off else own_water(installation, second_device(connection, path))[0]
    grouped = {group.group_id for group in groups}
    # I12.11: the only circuit takes every room VT hands over; with several, each its own.
    other = tuple(
        OtherAutomation(
            c.circuit_id,
            frozenset(z.zone_id for z in installation.zones_in(c.circuit_id)),
            c.circuit_id in requests,
            # W32: one value, not two — the water of its own takes the place of the need entered.
            None if circuit_group(c.circuit_id) in grouped else c.needed,
            every_room=installation.every_room,
            grouped=circuit_group(c.circuit_id) in grouped,
            # W61 (R8): its own way for the water, and whether an entity says it is open.
            own_way=c.own_way,
            way_told=c.circuit_id in ways,
        )
        for c in installation.circuits
        if c.control is CircuitControl.SEPARATE
    )
    # The rooms the main curve is judged by: those of the straight circuits that take it, where
    # there is a straight one and another circuit beside it.
    straight = any(c.control is CircuitControl.UNMIXED_SHARED for c in installation.circuits)
    curve_zones = (
        frozenset(z for rooms in _straight_on_main_curve(installation).values() for z in rooms)
        if straight and len(installation.circuits) > 1
        else None
    )
    mixing_options, mixing = _mixing_of(installation, mixing_sensors or {}, mixing_drives or {})
    ramp = _checked(value, "ramp_k_per_min")
    # W55: where its field is hidden, what is stored is kept, neither read nor judged.
    fall_shown = (
        not on_off
        and control_mode not in NO_CONTROL_MODES
        and water_fall_applies(installation, second_device(connection, path))
    )
    fall = _checked(data, FALL_RATE) if fall_shown else None
    comfort_offered = comfort_correction_offered()
    lowest_water = LowestWaterRule() if lowest_water is None else lowest_water
    if data.get("hard_min") == "":
        raise ValueError("hard_min: no value")  # emptied by hand: no value to run on (PB-24)
    stored_min = _checked(data, "hard_min")
    lowest = stored_min if stored_min is not None else lowest_water.default
    from_manual = not on_off and (
        lowest is None
        or (stored_min is not None and not lowest_water.confirmed(data.get(HARD_MIN_FOR)))
    )
    # W33: the outdoor cut-off, on by default here; never a reason to leave control out.
    cutoff, cutoff_problem_found = parse_outdoor_cutoff(data)
    # W61: the guard of open valves, off by default; never a reason to leave control out either.
    valve_guard, guard_problem_found = parse_valve_guard(data)
    # W4: the least pause after heating, off by default; likewise.
    least_pause, pause_problem_found = parse_least_pause(data)
    control = ControlConfig(
        curve=curve,
        limits=FlowLimits(
            hard_min=LOWEST_WATER_CONDENSING if lowest is None else lowest,
            hard_max=_curve_cap(data),
        ),
        # I8 (decision F2): the circuit's highest water temperature, else the default.
        circuit_max=circuit_max,
        boiler_max=boiler_max,
        other_automation=other,
        curve_zones=curve_zones,
        ramp_k_per_min=None if on_off else ramp,
        fall_k_per_min=fall,
        decision_interval_s=_required(value, "decision_interval_min") * MINUTE,
        # The relay sets no water temperature: nothing to correct (R5). I22: not offered in this
        # version — off whatever is stored, and nothing stored for it is judged.
        comfort_correction=comfort_offered and _yes_no(value, "comfort_correction") and not on_off,
        correction_max_k=(
            _required(value, "comfort_correction_max_k")
            if comfort_offered
            else _correction_limit_kept(value)
        ),
        # The relay path (R5, R6): heating on and off only, and its link is the relay itself —
        # never a hand-back for the boiler's signals, which never gate it.
        on_off=on_off,
        stale_hand_back_s=None if on_off else OUTAGE_LOST_S,
        # I13.8, I28.2: the house's one outdoor mean — slower with underfloor heating anywhere.
        outdoor_time_constant_s=outdoor_time_constant(house_emitters(installation)),
        # I28: the mixing valves the plugin runs — none on the relay, which sets no water.
        mixing=() if on_off else mixing,
        own_water=groups,
        elsewhere_zones=_main_curve_rooms(installation, groups),
        outside_zones=installation.outside_zones,
        outdoor_cutoff=cutoff,
        valve_guard=valve_guard,
        bypass=installation.boiler.bypass,
        least_pause=least_pause,
        hold_last_valves=data.get(HOLD_LAST_VALVES) is True,  # W9
    )
    loop = LoopConfig(
        control=control,
        # T7: each value's repeat is its device file's where the file gives it as the type control
        # writes it with, else the code's: an expiring one every keep-alive, a held one every 5
        # minutes.
        setpoint_guard=GuardConfig(
            write_type=write_type,
            keepalive_s=_repeat_s(
                writing.write_type, writing.repeat_s, write_type, WriteType.EXPIRING, KEEPALIVE_S
            ),
            refresh_s=_repeat_s(
                writing.write_type, writing.repeat_s, write_type, WriteType.HELD, HELD_REFRESH_S
            ),
            probe=probe_allowed(connection, path, data),
        ),
        switch_guard=GuardConfig(
            # An expiring heating switch is repeated with the keep-alive; a held one is sent on a
            # change, when it returns and every 5 minutes — the OTGW's CH= with every CS
            # keep-alive instead. Without an echo, heating on/off is never judged, only shown
            # unverified.
            write_type=ch_write_type,
            keepalive_s=_repeat_s(
                writing.ch_write_type,
                writing.ch_repeat_s,
                ch_write_type,
                WriteType.EXPIRING,
                KEEPALIVE_S,
            ),
            read_back=bool(data.get("ch_confirmed_entity")),
            two_valued=True,
            refresh_s=_repeat_s(
                writing.ch_write_type,
                writing.ch_repeat_s,
                ch_write_type,
                WriteType.HELD,
                HELD_REFRESH_S,
            ),
        ),
        # A heating switch the boiler may store is left alone: "off" is then a low setpoint.
        ch_writes=not on_off and switches,
        off_setpoint=_off_setpoint(value, safety, switches),
        relay=relay.config if on_off else None,
    )
    reactions = {
        str(alarm): AlarmReaction(reaction)
        for alarm, reaction in _mapping(data, "alarm_reactions").items()
        # Only the optional reaction is kept; a fixed one leaves nothing to choose, and any other
        # is no longer offered — a stored one is neutralised, whatever it holds (S-11, S-30).
        if str(alarm) in OPTIONAL_HAND_BACK_ALARMS and not on_off
    }
    options = ControlOptions(
        write_path=path,
        setpoint_entity=data.get("setpoint_entity") or None,
        ch_entity=data.get("ch_entity") or None,
        write_type=write_type,
        ch_write_type=ch_write_type,
        hand_back=HandBack(data["hand_back"]) if data.get("hand_back") else None,
        hand_back_value=_checked(data, "hand_back_value"),
        hand_back_value_effect=(
            ValueEffect(data["hand_back_value_effect"])
            if data.get("hand_back_value_effect")
            else None
        ),
        hand_back_entity=data.get("hand_back_entity") or None,
        hand_back_entity_write_type=WriteType(
            data.get("hand_back_entity_write_type") or WriteType.UNKNOWN
        ),
        hand_back_timeout_s=_hand_back_timeout_s(data),
        hand_back_timeout_stored=stored_timeout_min(data.get("hand_back_timeout_min")),
        gateway_id=data.get("gateway_id") or None,
        mqtt_top=data.get("mqtt_top") or None,
        mqtt_node=data.get("mqtt_node") or None,
        confirmed_entity=data.get("confirmed_entity") or None,
        ch_confirmed_entity=data.get("ch_confirmed_entity") or None,
        topology=Topology(data["topology"]) if data.get("topology") else None,
        thermostat_kind=parse_thermostat_kind(data.get("thermostat_kind")),
        loop=loop,
        alarm_reactions=reactions,
        thermostat_setpoint_entity=data.get("thermostat_setpoint_entity") or None,
        restart_entity=data.get("restart_entity") or None,
        own_room_controller=data.get("own_room_controller") is True,
        relay=relay,
        connection=connection,
        control_mode=control_mode,
        esphome_safe_start=data.get(ESPHOME_SAFE_START) is True,
        vt_boiler_helper=data.get(VT_HELPER) or None,
        lowest_water_from_manual=from_manual,
        boiler_technology_not_answered=not on_off and not lowest_water.answered,
        lowest_water_stand_in=not on_off and lowest is None,
        mixing=mixing_options,
        second=second_options(installation, connection, path),
        outdoor_cutoff_problem=cutoff_problem_found,
        valve_guard_problem=guard_problem_found,
        least_pause_problem=pause_problem_found,
    )
    working = replace(loop.control, working_thermostat=working_thermostat(options))
    return replace(options, loop=replace(loop, control=working))


def _off_setpoint(value: Mapping[str, Any], safety: ConnectionSafety, switch: bool) -> float:
    """What "off" writes where it is a setpoint: without a heating switch, the device's own
    "off" its file gives (T6; EMS-ESP's "Force Heating Off", 0 — decision 4); elsewhere the
    option."""
    own = None if switch else safety.own_off_setpoint
    return _required(value, "off_setpoint") if own is None else own


def off_as_low_setpoint_allowed(control: ControlOptions) -> bool:
    """Decision 11 of 0.2.2, and its exception (decision 4 of I6): "off" as a low setpoint is
    blocked, except where the device's file says its own low setpoint stops heating and it
    falls back by itself (T6: EMS-ESP), with the setpoint declared expiring — a stopped Home
    Assistant then leaves the boiler on its own control within about a minute."""
    return OFF_AS_LOW_SETPOINT_ALLOWED or (
        control_safety(control).own_off_setpoint is not None
        and control.write_type is WriteType.EXPIRING
    )


def own_room_controller_offered(path: WritePath | None, topology: Topology | None) -> bool:
    """Where the tick "the boiler has its own room controller" is offered (answers F, M): the
    entity path with the virtual topology — with a gateway the thermostat on its terminals
    already counts, and with nothing on them a hand-back stops heating anyway — and the relay
    path, where the tick counts only with the rest state "on" (``relay_working_thermostat``)."""
    if path is WritePath.RELAY:
        return True
    return path is WritePath.ENTITY and topology is Topology.VIRTUAL


def own_room_controller_counts(control: ControlOptions) -> bool:
    """The tick counts: stored where it is offered, and with a hand-back that leaves the boiler
    heating — with a hand-back value declared "heating stops" (refused in the form) there is
    nothing for the controller to take over; on the relay path only with the rest state "on"
    (answer M). A tick stored anywhere else is ignored."""
    if not control.own_room_controller:
        return False
    if control.write_path is WritePath.RELAY:
        return relay_working_thermostat(ticked=True, rests_on=control.relay.rests_on)
    if not own_room_controller_offered(control.write_path, control.topology):
        return False
    return not (
        control.hand_back is HandBack.VALUE
        and control.hand_back_value_effect is ValueEffect.HEATING_STOPS
    )


def relay_working_thermostat(*, ticked: bool, rests_on: bool) -> bool:
    """Answer M, for the relay path (X8): the tick counts as a working thermostat only where
    the relay rests "on" — the relay is the boiler's heat-demand contact, so the boiler's own
    room controller then heats; with the rest state "off" nothing would. A relay resting "on"
    without the tick is no working thermostat either."""
    return ticked and rests_on


def working_thermostat(control: ControlOptions) -> bool:
    """Decision 3 (answers F, M): with every zone unknown, is there something to hand the boiler
    to that heats by the rooms? A gateway with an OpenTherm thermostat declared on its
    terminals, or the boiler's own room controller where the tick counts. Not a hand-back value
    declared "own control" without the tick — its effect is "own control resumes" (Y1), but
    nothing says a room controller heats by the rooms then — nor "device decides", nor a
    stand-alone gateway, nor a gateway whose terminals hold something else or were not answered
    for. On the relay path the tick itself is read, with the rest state (answer M): its hand-back
    effect is the rest state either way."""
    if control.write_path is WritePath.RELAY:
        return own_room_controller_counts(control)
    if hand_back_effect(control) is HandBackEffect.THERMOSTAT_TAKES_OVER:
        return control.thermostat_kind is ThermostatKind.OPENTHERM
    return own_room_controller_counts(control)


def _write_ignored_offered(control: ControlOptions) -> bool:
    """Decision 7: the reaction to an ignored write is offered where a hand-back returns the
    boiler to a thermostat — an OpenTherm thermostat declared on the gateway's terminals — or to
    the boiler's own control; never stand-alone, with an undeclared effect ("device decides"),
    or on the relay path, whatever its rest state (X8: an ignored relay command informs)."""
    if control.write_path is WritePath.RELAY:
        return False
    effect = hand_back_effect(control)
    if effect is HandBackEffect.THERMOSTAT_TAKES_OVER:
        return control.thermostat_kind is ThermostatKind.OPENTHERM
    return effect is HandBackEffect.OWN_CONTROL_RESUMES


def migrated_reactions(control: Mapping[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Y1's entry migration of the stored alarm reactions: only the one decision 7 still
    offers stays — an ignored write's, kept even where it is not offered now (a gateway entry
    whose thermostat question is not answered yet: answered, it is offered again; until then
    ``ControlOptions.reaction`` makes it inform, PB-72); and the names of those that were set
    to hand back and now only inform (the fixed hand-backs are not among them)."""
    stored = control.get("alarm_reactions")
    if not isinstance(stored, Mapping):
        return {}, []
    kept: dict[str, Any] = {}
    removed: list[str] = []
    for alarm, reaction in stored.items():
        name = str(alarm)
        if name in OPTIONAL_HAND_BACK_ALARMS:
            kept[name] = reaction
        elif reaction == AlarmReaction.HAND_BACK.value and name not in ALWAYS_HAND_BACK_ALARMS:
            removed.append(name)
    return kept, sorted(removed)


def write_ignored_offered(data: Mapping[str, Any] | None) -> bool:
    """The form's question, from a stored control section: is the reaction to an ignored write
    offered? A section that cannot be read offers nothing."""
    if not isinstance(data, Mapping):
        return False
    try:
        path = WritePath(str(data["write_path"]))
        control = ControlOptions(
            write_path=path,
            hand_back=HandBack(data["hand_back"]) if data.get("hand_back") else None,
            hand_back_value_effect=(
                ValueEffect(data["hand_back_value_effect"])
                if data.get("hand_back_value_effect")
                else None
            ),
            topology=Topology(data["topology"]) if data.get("topology") else None,
            thermostat_kind=parse_thermostat_kind(data.get("thermostat_kind")),
            own_room_controller=data.get("own_room_controller") is True,
        )
    except KeyError, TypeError, ValueError:
        return False
    return _write_ignored_offered(control)


def thermostat_kind_blocker(control: ControlOptions) -> str | None:
    """Decision 1 (S-01): what the answer about the gateway's thermostat terminals blocks, on a
    gateway topology — an on/off contact (the gateway's ``CH=0`` would mask it after a crash),
    "I don't know" or no answer (answer K), or an answer the topology contradicts. ``None``
    where it allows control, or without a gateway topology."""
    topology = control.topology
    if topology is None or topology not in GATEWAY_TOPOLOGIES:
        return None
    kind = control.thermostat_kind
    if kind is None:
        return "thermostat_kind_unknown"
    if kind is ThermostatKind.UNKNOWN:
        return "thermostat_kind_dont_know"  # its own text (PB-73)
    if kind is ThermostatKind.ON_OFF:
        return "thermostat_on_off"
    if kind_contradicts_topology(topology, kind):
        return "thermostat_kind_contradicts_topology"
    return None


def kind_contradicts_topology(topology: Topology, kind: ThermostatKind) -> bool:
    """An OpenTherm thermostat with stand-alone, nothing with a thermostat (the form's check)."""
    return _CONTRADICTING_KIND.get(topology) is kind


def thermostat_kind_missing(control: ControlOptions) -> bool:
    """A gateway entry without an answer to the thermostat-terminals question — made before
    0.2.2, or holding one this version cannot read: control stays stopped, and a notice asks for
    the answer (answer K). An explicit "I don't know" is an answer."""
    return (
        control.configured
        and control.topology in GATEWAY_TOPOLOGIES
        and control.thermostat_kind is None
    )


def technology_missing(control: ControlOptions) -> bool:
    """The owner's decision of 2026-11-30: water-temperature control set up for an entry stored
    as "not condensing" before the technology was asked — control waits, and a repair asks
    whether the boiler is low-temperature or standard, with its manual's lowest water. Monitoring
    only, the relay and an entry without control are not held."""
    return (
        control.configured
        and control.boiler_technology_not_answered
        and control.control_mode not in NO_CONTROL_MODES
    )


def wall_thermostat_applies(control: ControlOptions) -> bool:
    """Whether the wall thermostat's fallback is shown: a gateway with an OpenTherm thermostat
    declared on its terminals — after a hand-back it heats by its own setting."""
    return (
        control.configured
        and control.topology is Topology.GATEWAY_WITH_THERMOSTAT
        and control.thermostat_kind is ThermostatKind.OPENTHERM
    )


def hand_back_effect(control: ControlOptions) -> HandBackEffect | None:
    """The effect of a hand-back: a relay's rest state (X8, R9); the boiler's own room controller
    where the user ticked it (and it counts); for a hand-back value, what the user declared it
    does — "own control" is its own effect (Y1); else what the declared topology leads to.
    ``None`` where control cannot run."""
    if control.write_path is WritePath.RELAY:
        if control.relay.rests_on:
            return HandBackEffect.RELAY_RESTS_ON
        return HandBackEffect.RELAY_RESTS_OFF
    if own_room_controller_counts(control):
        return HandBackEffect.OWN_CONTROL_RESUMES
    if control.hand_back is HandBack.VALUE and control.hand_back_value_effect is not None:
        if control.hand_back_value_effect is ValueEffect.HEATING_STOPS:
            return HandBackEffect.HEATING_STOPS
        return HandBackEffect.OWN_CONTROL_RESUMES
    return (
        {
            Topology.GATEWAY_WITH_THERMOSTAT: HandBackEffect.THERMOSTAT_TAKES_OVER,
            Topology.GATEWAY_STANDALONE: HandBackEffect.HEATING_STOPS,
            Topology.VIRTUAL: HandBackEffect.DEVICE_DECIDES,
        }.get(control.topology)
        if control.topology is not None
        else None
    )


# Where nothing heats the house once control lets go.
_STOPS_HEATING = frozenset({HandBackEffect.HEATING_STOPS, HandBackEffect.RELAY_RESTS_OFF})


def hand_back_stops_heating(control: ControlOptions) -> bool | None:
    """A hand-back stops heating: nothing heats the house once control lets go — a relay resting
    "off" included, unless a thermostat in parallel heats (X8). ``None`` where control cannot
    run, so no effect is known."""
    effect = hand_back_effect(control)
    return None if effect is None else effect in _STOPS_HEATING


def _stored_section(data: object) -> ControlOptions | None:
    """A stored control section as options; ``None`` where it cannot be read. The effect of a
    hand-back needs the section alone, so a bare installation stands in for one that may not be
    readable."""
    if not isinstance(data, Mapping):
        return None
    try:
        return parse_control(data, Installation(Boiler(BoilerClass.READ_ONLY), ()), None)
    except Exception:  # whatever cannot be read tells nothing
        return None


def section_stops_heating(data: object) -> bool | None:
    """Whether a hand-back through a stored control section — the options', or those the control
    was taken with — stops heating; ``None`` where it holds no control or cannot be read."""
    control = _stored_section(data)
    if control is None or not control.configured:
        return None
    return hand_back_stops_heating(control)


def _monitoring_only(options: Mapping[str, Any]) -> bool:
    boiler = options.get("boiler")
    return isinstance(boiler, Mapping) and boiler.get("control_mode") == ControlMode.MONITOR.value


class FailedSetupReport(StrEnum):
    """What a setup that fails tells of the house (SB-10): its repair issue's translation key."""

    NOT_HEATED = "setup_failed_not_heated"
    MAY_NOT_BE_HEATED = "setup_failed_may_not_be_heated"


def failed_setup_report(
    options: object, state: Mapping[str, Any] | None
) -> FailedSetupReport | None:
    """SB-10 (decision 12): a setup that failed, where a hand-back stops heating — by the
    options' control section where it can be read, else by the options the control was taken
    with (``taken_with`` in the stored control state ``state``; ``None`` where it could not be
    read) — and the stored wish is not a clear "off": the plugin did not start and the house is
    not heated. A wish never stored or unreadable counts as "on" (the cautious side). Where
    neither section tells what a hand-back does, the house may not be heated. Nothing where the
    options hold no control section — a setup that worked would not heat either — or the
    hand-back leaves heating to a thermostat or the boiler's own control; nor where monitoring
    only is chosen and the stored state shows no session holding the boiler: the plugin never
    takes it there (finding 6 of the part-1 check D; I8 B7: the gateway's "monitor mode" is
    monitoring only)."""
    if not isinstance(options, Mapping) or not has_control_section(options):
        return None
    if state is not None and state.get("enabled") is False:
        return None
    section = options[CONTROL]
    stops = section_stops_heating(section)
    if stops is None and state is not None:
        taken_with = state.get("taken_with")
        stops = section_stops_heating(taken_with)
        if stops is None and taken_with is None and _monitoring_only(options):
            return None
    if stops is False:
        return None
    return FailedSetupReport.NOT_HEATED if stops else FailedSetupReport.MAY_NOT_BE_HEATED


class FrostProtection(StrEnum):
    """Who keeps frost protection now (S-57), as the control switch shows it."""

    VT = "vt"  # the session controls: VT's frost preset and central mode, through the plugin
    THERMOSTAT = "thermostat"  # handed back to the thermostat
    BOILER = "boiler"  # a hand-back stops heating: the boiler's own, if it has one
    DEVICE = "device"  # the boiler's or the device's own control


_FROST_PROTECTION_AFTER = {
    HandBackEffect.THERMOSTAT_TAKES_OVER: FrostProtection.THERMOSTAT,
    HandBackEffect.HEATING_STOPS: FrostProtection.BOILER,
    HandBackEffect.DEVICE_DECIDES: FrostProtection.DEVICE,
    HandBackEffect.OWN_CONTROL_RESUMES: FrostProtection.DEVICE,
    # A relay resting "off": the boiler's own, if it has one (or a thermostat in parallel); one
    # resting "on": the boiler's own control.
    HandBackEffect.RELAY_RESTS_OFF: FrostProtection.BOILER,
    HandBackEffect.RELAY_RESTS_ON: FrostProtection.DEVICE,
}


def frost_protection_by(control: ControlOptions, controlling: bool) -> FrostProtection | None:
    """S-57: VT, through the plugin, while its session controls (I12.10: frost protection is
    VT's); otherwise whoever the hand-back's effect leaves the boiler with. ``None`` where the
    effect is not known (control cannot run)."""
    if controlling:
        return FrostProtection.VT
    effect = hand_back_effect(control)
    return None if effect is None else _FROST_PROTECTION_AFTER[effect]


def hand_back_heating_on(control: ControlOptions) -> bool:
    """The safe hand-back's heating part (S-27): a heating switch goes back on where the boiler
    returns to a thermostat or its own control ("thermostat takes over", "device decides", and
    "own control resumes", the user's tick), and is left as it is where the hand-back stops
    heating. An effect not known turns it on: missing data never switches heating off by
    itself. A relay goes to its rest state: on only where the user chose "on"."""
    return hand_back_effect(control) not in _HEATING_LEFT_AS_IT_IS


def highest_water_temperature(control: ControlConfig) -> float:
    """The highest water temperature control may write: the hard maximum, and the circuit's and
    the boiler's where they are set."""
    return min(
        value
        for value in (control.limits.hard_max, control.circuit_max, control.boiler_max)
        if value is not None
    )


def fixed_keys(path: object, *, owed: bool) -> tuple[str, ...]:
    """What cannot change while control holds the boiler through ``path`` (a stored write
    path) — and, ``owed``, while a hand-back is owed: what the hand-back goes through, and what
    judges its release there (PB-09), by the path's own confirmation (``PATH_SAFETY``, T6): a
    hand-back owed goes out, and is judged, through the path the boiler was taken with, whatever
    the files say now — the check ties a file's confirmation to its route's path."""
    judged = RELEASE_JUDGED_BY.get(safety_for(None, path).confirmed_by or "", ())
    return (*HAND_BACK_KEYS, *(key for key in judged if owed or key not in FIXED_WHILE_OWED_ONLY))


def lowest_above_max(control: ControlConfig) -> bool:
    """PB-26: the lowest water temperature above the highest — a circuit's or the boiler's
    maximum below it. The hand-back writes the lowest first, and control could never give it."""
    return control.limits.hard_min > highest_water_temperature(control)


def hand_back_value_above_max(value: float | None, highest: float) -> bool:
    """S-21: the hand-back value is exempt only from the lowest water temperature."""
    return value is not None and value > highest


def off_near_hand_back_value(off_setpoint: float, hand_back_value: float | None) -> bool:
    """S-49: "off" this close to the hand-back value would read as the hand-back."""
    return hand_back_value is not None and abs(off_setpoint - hand_back_value) <= (
        OFF_NEAR_HAND_BACK_K
    )


def hand_back_value_problems(control: ControlOptions) -> list[str]:
    """What makes a hand-back value unsafe (translation keys), the form's check and a blocker
    alike: above the highest water temperature (S-21) — it is never clamped, as a clamped value
    would mean something else to the device; and "off" sent as a low setpoint within half a
    kelvin of a value that returns the boiler to its own control (S-49)."""
    if control.hand_back is not HandBack.VALUE or control.hand_back_value is None:
        return []
    found: list[str] = []
    highest = highest_water_temperature(control.loop.control)
    if hand_back_value_above_max(control.hand_back_value, highest):
        found.append("hand_back_value_above_max")
    if (
        not control.loop.ch_writes
        and control.hand_back_value_effect is ValueEffect.OWN_CONTROL
        and off_near_hand_back_value(control.loop.off_setpoint, control.hand_back_value)
    ):
        found.append("off_setpoint_near_hand_back_value")
    return found


def heating_writes(data: Mapping[str, Any], connection: str | None = None) -> bool:
    """Whether stored control options switch heating with a heating switch — a gateway always,
    with its flag (CH); the entity path with a heating switch declared expiring or held —
    rather than sending "off" as a low setpoint. A write type this version does not know counts
    as none; one the connection's file fixes wins over the one stored (T5). The relay switches
    heating itself (X8). How "off" is written is the safety layer of ``connection`` through the
    stored path (``safety_for``, T6)."""
    if safety_for(connection, data.get("write_path")).off_method in (GATEWAY_FLAG, RELAY_OFF):
        return True
    fixed = connection_fixed_write_types(connection).get("ch_write_type")
    try:
        ch_write_type = fixed or WriteType(data.get("ch_write_type") or WriteType.UNKNOWN)
    except ValueError:
        return False
    return bool(data.get("ch_entity")) and ch_write_type in WRITABLE_TYPES


def _roles(control: ControlOptions) -> list[str]:
    """The entities control writes to, one per role in use: the setpoint entity, the heating
    switch (whatever its write type: declared as the heating switch, it is that), and the
    external-control switch where the hand-back uses it."""
    found = [control.setpoint_entity, control.ch_entity]
    if control.hand_back is HandBack.SWITCH:
        found.append(control.hand_back_entity)
    return [entity for entity in found if entity]


def one_entity_in_two_roles(control: ControlOptions) -> bool:
    """X5.1 (P-03): one entity picked for two roles — the heating switch as the external-control
    switch, say — would be switched on and off by every hand-back for ever. A role left empty is
    no duplicate."""
    roles = _roles(control)
    return len(roles) != len(set(roles))


def curve_problems(curve: HeatingCurve | None, hard_min: float) -> list[tuple[str, str]]:
    """X5.8 (P-68; provisional, K4), for the curve a slope and shift set (I14.11): what does not
    fit together in it and its limits, as (field, translation key) — the lowest water
    temperature at or above the curve even at its design point, where the curve would never
    count. A curve steeper than the highest water temperature is no problem: the limits hold it,
    as a boiler's own limit holds its curve. Nothing is checked without a curve."""
    if curve is None:
        return []
    if hard_min >= curve.flow(curve.design_outdoor):
        return [("hard_min", "hard_min_not_below_design_flow")]
    return []


def relay_in_another_role(
    control: ControlOptions,
    signals: Collection[Signal] | Mapping[Signal, str] | None = None,
    others: Collection[str] = (),
) -> bool:
    """R2: the relay is an entity the options already use in another role — one control reads
    or writes, a mapped signal (``signals``, where given as their entities), or any other the
    options name (``others``: zones, their foreign-heat sources, circuits, weather — PB-70: a
    stove's switch would be switched as the boiler and read back as foreign heat)."""
    entity = control.relay.entity
    if not entity:
        return False
    roles = [
        e
        for e in (
            control.setpoint_entity,
            control.ch_entity,
            control.hand_back_entity,
            control.confirmed_entity,
            control.ch_confirmed_entity,
            control.thermostat_setpoint_entity,
            control.restart_entity,
        )
        if e
    ]
    if isinstance(signals, Mapping):
        roles += [str(e) for e in signals.values()]
    return entity in roles or entity in others


def relay_blockers(
    control: ControlOptions,
    signals: Collection[Signal] | Mapping[Signal, str] | None = None,
    others: Collection[str] = (),
) -> list[str]:
    """What the relay path lacks (R1–R3): the relay, a switch or a boiler thermostat entity used
    in no other role, and the separate-contact tick (answer G)."""
    found: list[str] = []
    entity = control.relay.entity
    if not entity:
        found.append("no_relay_entity")
    elif entity.split(".", 1)[0] not in RELAY_DOMAINS:
        found.append("relay_domain_not_supported")
    elif relay_in_another_role(control, signals, others):
        found.append("relay_in_another_role")
    if not control.relay.separate_contact:
        found.append("relay_contact_not_confirmed")
    return found


def _vt_blockers(control: ControlOptions) -> list[str]:
    """No helper for VT's central boiler, which decides whether the boiler heats (I12) — or one
    that is no ``input_boolean``. No room is asked for: the rooms are VT's, known at run time,
    and VT's decision needs none of the plugin's (I12.11)."""
    return [] if vt_helper_valid(control.vt_boiler_helper) else ["no_vt_boiler_helper"]


def config_blockers(
    control: ControlOptions,
    installation: Installation,
    shared_signals: Mapping[Signal, Signal] | None = None,
    *,
    signals: Collection[Signal] | Mapping[Signal, str] | None = None,
    others: Collection[str] = (),
    hot_water: Collection[str] = (),
    named: Collection[str] = (),
    returns: Collection[str] = (),
) -> list[str]:
    """What the configuration still lacks for control (translation keys). ``shared_signals``:
    signals dropped because their entity feeds an earlier one (``EntryConfig.shared_signals``,
    X5.2). ``signals``: the mapped signals (``EntryConfig.signals``) — water-temperature control
    needs flame and flow among them (X8); ``None``: not given here, not checked. ``others``:
    every other entity the options name (``EntryConfig.watched_entities``), none of which may
    be the relay (PB-70). ``hot_water``: the user's hot-water controls
    (``EntryConfig.hot_water_controls``), none of which control may write or read (I19.2).
    ``named``: every entity the options name outside the signals and the control section
    (``EntryConfig.entities_beside_control``), none of which may be a read-back (I19.6).
    ``returns``: the circuits' return sensors (``EntryConfig.circuit_return_entities``), none of
    which may be an entity of the circuit the boiler mixes (W32); no other rule asks. The order is
    the one the table in ``tests/test_control_config.py`` pins (P-115)."""
    if control.control_mode in NO_CONTROL_MODES:
        # Chosen on purpose (decision 6): the one reason, whatever a stored section lacks.
        return [f"control_mode_{control.control_mode.value}"]
    abilities = None if control.connection is None else connection_abilities(control.connection)
    if control.connection is not None and abilities is None:
        # T4: no checked device file gives the connection — monitoring only, until a plugin
        # update fixes the file; nothing else can be judged.
        return [DEVICE_FILE_NOT_CHECKED]
    if not control.configured:
        return ["no_write_path"]
    found = [
        *_connection_blockers(control, abilities),
        *_class_blockers(control, installation, shared_signals),
        *_hot_water_blockers(control, hot_water),
    ]
    if control.write_path is WritePath.RELAY:
        # The relay sets no water temperature: the setpoint, topology, read-back, curve and
        # circuit rules do not apply; VT's decision does (R1, I12).
        return [
            *found,
            *relay_blockers(control, signals, others),
            *_vt_blockers(control),
            *([MIXING_ON_RELAY] if control.mixing else []),
            *second_blockers(control, installation),
        ]
    return [
        *found,
        *_signal_blockers(signals),
        *_target_blockers(control),
        *_read_back_blockers(control, signals, shared_signals, named),
        *_topology_blockers(control),
        *_curve_blockers(control),
        *circuit_blockers(installation, control, signals, [*named, *hot_water, *returns]),
        *mixing_blockers(control, installation, signals),
        *_vt_blockers(control),
        *_off_blockers(control),
    ]


def mixing_blockers(
    control: ControlOptions,
    installation: Installation,
    signals: Collection[Signal] | Mapping[Signal, str] | None = None,
) -> list[str]:
    """I28.1: a circuit behind a mixing valve the plugin runs lacks a setting — its highest water
    temperature, its target, the mixed water's sensor, its drive or the drive's entity —; a floor
    on it without its own safety limiter confirmed (EN 1264-4 §4.2.2.5.1); or one
    of its entities is in another role: the sensor the drive's entity, either one a boiler signal
    (the boiler's flow above all: the plugin would read the boiler's water as the mixed water's),
    an entity control writes or reads, a room or a room's device (a VT thermostat written as a
    valve), or one another mixing circuit names. What the form refuses, for options that reach
    the plugin without it."""
    found: list[str] = []
    if any(not m.complete for m in control.mixing):
        found.append(MIXING_INCOMPLETE)
    if any(m.limiter_missing for m in control.mixing):
        found.append(MIXING_FLOOR_LIMITER)
    taken = set(control.entities)
    if isinstance(signals, Mapping):
        taken |= {str(entity) for entity in signals.values()}
    for zone in installation.zones:
        taken |= {zone.zone_id, *zone.devices}
    seen: set[str] = set()
    for m in control.mixing:
        own = [e for e in (m.sensor, m.entity) if e]
        if len(set(own)) < len(own) or any(e in taken or e in seen for e in own):
            found.append(MIXING_ENTITY_IN_TWO_ROLES)
            break
        seen.update(own)
    return found


def _connection_blockers(
    control: ControlOptions, abilities: ConnectionAbilities | None
) -> list[str]:
    """What the connection asks of the control section (I6), as its device file gives it
    (``abilities``, T4): its write path — a section left from another connection is not run
    until set up again; a topology it takes, where its write path takes it (that path's own
    blocker otherwise) — the virtual one for a controller on Home Assistant's side; each tick
    its file names (decision 3, T5: ESPHome's safe start). An entry made before the question
    (``None``) has none of them."""
    if abilities is None:
        return []
    if abilities.write_path is not control.write_path:
        return ["connection_not_for_path"]
    found: list[str] = []
    topology = control.topology
    if (
        topology is not None
        and control.write_path is not None
        and topology in PATH_TOPOLOGIES[control.write_path]
        and topology not in abilities.topologies
    ):
        found.append("topology_not_for_connection")
    ticked = {ESPHOME_SAFE_START: control.esphome_safe_start}
    found.extend(
        CONFIRMATION_BLOCKERS[tick] for tick in abilities.form.must_confirm if not ticked[tick]
    )
    return found


def _class_blockers(
    control: ControlOptions,
    installation: Installation,
    shared_signals: Mapping[Signal, Signal] | None,
) -> list[str]:
    """A boiler class the path cannot control, and one entity feeding two signals."""
    found: list[str] = []
    boiler_class = installation.boiler.boiler_class
    if boiler_class in _MONITOR_ONLY_CLASSES:
        found.append("boiler_class_no_control")
    elif (control.write_path is WritePath.RELAY) != (boiler_class is BoilerClass.ON_OFF):
        found.append("path_not_for_boiler_class")
    if shared_signals:
        found.append("entity_for_two_signals")
    return found


def _hot_water_blockers(control: ControlOptions, hot_water: Collection[str]) -> list[str]:
    """I19.2: an entity control writes or reads — the heating target or switch, the
    external-control switch, a read-back, the relay … — that is also one of the user's hot-water
    controls (a hand edit, or options saved before the form checked both ways): control would
    write heating water into hot water's setpoint, or switch hot water off."""
    return [HOT_WATER_CONTROL_CLASH] if set(control.entities) & set(hot_water) else []


def _signal_blockers(signals: Collection[Signal] | Mapping[Signal, str] | None) -> list[str]:
    """Water-temperature control needs flame and flow mapped (X8); not checked without them."""
    if signals is None:
        return []
    found: list[str] = []
    if Signal.FLAME not in signals:
        found.append("no_flame_signal")
    if Signal.FLOW not in signals:
        found.append("no_flow_signal")
    return found


def _target_blockers(control: ControlOptions) -> list[str]:
    """What the writes go to and what reads them back: one entity in two roles, the path's own
    target — the entity path's setpoint entity, heating switch and hand-back, the gateway, the
    firmware's topics — and the confirmed setpoint."""
    found: list[str] = []
    if one_entity_in_two_roles(control):
        found.append("hand_back_switch_is_heating_switch")
    path = control.write_path
    if path is WritePath.ENTITY:
        found += _entity_path_blockers(control)
    elif path is WritePath.OPENTHERM_GW and not control.gateway_id:
        found.append("no_gateway")
    elif path is WritePath.OTGW_MQTT and not (control.mqtt_top and control.mqtt_node):
        found.append("no_mqtt_topic")
    elif path is WritePath.OTGW_MQTT and not (
        _stored_topic_valid(control.mqtt_top) and _stored_topic_valid(control.mqtt_node)
    ):
        found.append("mqtt_topic_invalid")
    if not control.confirmed_entity:
        found.append("no_confirmed_setpoint")
    elif control.thermostat_setpoint_entity == control.confirmed_entity:
        # The boiler's read-back shows the plugin's value, not the thermostat's request (PB-70).
        found.append("thermostat_setpoint_same_as_read_back")
    return found


def _read_back_blockers(
    control: ControlOptions,
    signals: Collection[Signal] | Mapping[Signal, str] | None,
    shared_signals: Mapping[Signal, Signal] | None,
    named: Collection[str],
) -> list[str]:
    """I19.6: a read-back that is an entity the options name in another role."""
    clash = read_backs_in_another_role(control, signals, shared_signals, named)
    return [READ_BACK_IN_ANOTHER_ROLE] if clash else []


def read_backs_in_another_role(
    control: ControlOptions,
    signals: Collection[Signal] | Mapping[Signal, str] | None = None,
    shared_signals: Mapping[Signal, Signal] | None = None,
    named: Collection[str] = (),
) -> tuple[str, ...]:
    """I19.6: control's read-backs (``confirmed_entity``, ``ch_confirmed_entity``) that are also
    an entity the options name in another role — another signal (``signals`` as their
    entities), another entity of control's, or one of ``named``
    (``EntryConfig.entities_beside_control``: a circuit's, a room's, the weather, VT's
    thresholds). Control would
    judge its writes, and a hand-back's release, by that entity's value: a value away from the
    plugin's read as a release, one near it as confirmed. A read-back may read its own
    target back — the setpoint entity shows what it holds, the heating switch its own state
    (both unverified, S-09). Where a more particular rule names the clash, it is left to it: the
    thermostat's request as the setpoint's read-back (PB-70), the setpoint's read-back dropped
    as a signal for an earlier one (one entity, two signals: X5.2), a hot-water control
    (I19.2)."""
    mapped = signals if isinstance(signals, Mapping) else {}
    kept_instead = (shared_signals or {}).get(Signal.CH_SETPOINT)
    beside = {*named, control.hand_back_entity, control.restart_entity, control.vt_boiler_helper}
    setpoint_others = {
        control.ch_entity,
        control.ch_confirmed_entity,
        *(e for s, e in mapped.items() if s not in (Signal.CH_SETPOINT, kept_instead)),
    }
    heating_others = {
        control.setpoint_entity,
        control.confirmed_entity,
        control.thermostat_setpoint_entity,
        *mapped.values(),
    }
    return tuple(
        key
        for key, read_back, others in (
            ("confirmed_entity", control.confirmed_entity, setpoint_others),
            ("ch_confirmed_entity", control.ch_confirmed_entity, heating_others),
        )
        if read_back and read_back in others | beside
    )


def mqtt_topic_valid(value: object) -> bool:
    """A topic level the plugin can publish under: no wildcards, spaces or empty text — spaces
    around it aside, which the form drops."""
    if not isinstance(value, str):
        return False
    level = value.strip().strip("/")
    return bool(level) and not any(c in "+#" or c.isspace() for c in level)


def _stored_topic_valid(value: object) -> bool:
    """A stored topic level: valid, and without the spaces around it the form would drop."""
    return mqtt_topic_valid(value) and isinstance(value, str) and value == value.strip()


def _entity_path_blockers(control: ControlOptions) -> list[str]:
    """The entity path: its setpoint entity and write type, a heating switch (decision 11) and
    a hand-back that is known and does not wear the boiler's memory."""
    found: list[str] = []
    if not control.setpoint_entity:
        found.append("no_setpoint_entity")
    if control.write_type not in WRITABLE_TYPES:
        found.append("write_type_not_supported")
    if not control.loop.ch_writes and not off_as_low_setpoint_allowed(control):
        found.append("no_heating_switch")  # decision 11: the monitor only (K4 left it standing)
    if (
        control.hand_back is None
        or (control.hand_back is HandBack.SWITCH and not control.hand_back_entity)
        or (
            control.hand_back is HandBack.VALUE
            and (control.hand_back_value is None or control.hand_back_value_effect is None)
        )
    ):
        found.append("no_hand_back")
    elif control.hand_back is HandBack.TIMEOUT and control.write_type is not WriteType.EXPIRING:
        # Only a lapsing value goes back on its own; any other would stay for good.
        found.append("timeout_needs_expiring_writes")
    elif (
        control.hand_back is HandBack.SWITCH
        and control.hand_back_entity_write_type not in WRITABLE_TYPES
    ):
        # A switch the boiler may store would be worn by every take and hand-back (P-40).
        found.append("hand_back_switch_not_writable")
    return found + hand_back_value_problems(control)


def _topology_blockers(control: ControlOptions) -> list[str]:
    """A topology that allows control and suits the path, and — on a gateway topology — the
    answer about the thermostat terminals (decision 1, on every path that takes one)."""
    found: list[str] = []
    path = control.write_path
    if control.topology is None:
        found.append("no_topology")
    elif path is not None and control.topology not in PATH_TOPOLOGIES[path]:
        found.append("topology_not_for_path")
    if (kind := thermostat_kind_blocker(control)) is not None:
        found.append(kind)
    return found


def _curve_blockers(control: ControlOptions) -> list[str]:
    """The curve's values fitting together (P-68); it always has a slope (I14.12). A boiler that
    does not condense without its lowest water temperature entered: that alone — the value in
    the limits only stands in (the owner's decision of 2026-11-30)."""
    if control.boiler_technology_not_answered:
        return ["boiler_technology_not_answered"]
    if control.lowest_water_from_manual:
        return ["lowest_water_from_manual"]
    curve, limits = control.loop.control.curve, control.loop.control.limits
    found = [key for _field, key in curve_problems(curve, limits.hard_min)]
    if lowest_above_max(control.loop.control):
        found.append("hard_min_above_max")
    return found


def second_blockers(
    control: ControlOptions | None,
    installation: Installation,
    signals: Collection[Signal] | Mapping[Signal, str] | None = None,
    named: Collection[str] = (),
) -> dict[str, tuple[str, ...]]:
    """W32 (R6.3): what a circuit the boiler mixes itself lacks for control, each blocker with the
    circuits it concerns. Where the connection cannot set it, that alone. ``named``: the other
    entities the options name: none may be one of this circuit's — control would write the water
    of one thing to another. Without ``control`` the connection is not known: nothing sets it."""
    circuits = through_boiler(installation)
    if not circuits:
        return {}
    ids = tuple(c.circuit_id for c in circuits)
    path = None if control is None else control.write_path
    if path in OTGW_PATHS:
        return {SECOND_GATEWAY_FAULTY: ids}
    device = second_device(None if control is None else control.connection, path)
    if control is None or device is None:
        return {SECOND_NOT_SETTABLE: ids}
    found: dict[str, tuple[str, ...]] = {}
    if device is SecondDevice.EMS_ESP:
        found[SECOND_CONTROL_UNIT_NOT_ANSWERED] = tuple(
            c.circuit_id for c in circuits if c.boiler_controls is None
        )
        found[SECOND_CONTROL_UNIT] = tuple(c.circuit_id for c in circuits if c.boiler_controls)
    found[SECOND_TWO] = ids if len(ids) > 1 else ()
    taken = {*control.entities, *named, *(m.entity for m in control.mixing if m.entity)}
    if isinstance(signals, Mapping):
        taken |= {str(entity) for entity in signals.values()}
    found[SECOND_ENTITIES_MISSING] = tuple(
        c.circuit_id
        for c in circuits
        if not _second_entities_fit(c, device)
        or taken & {c.second_setpoint, c.second_switch, *_second_reads(c, device)}
    )
    floors = {c.circuit_id: installation.unmixed_underfloor(c) for c in circuits}
    found[SECOND_FLOOR_NOT_ANSWERED] = tuple(
        c.circuit_id
        for c in circuits
        if floors[c.circuit_id] is None
        # Through EMS-ESP it is asked only once no control unit of the boiler runs the circuit.
        and (device is not SecondDevice.EMS_ESP or c.boiler_controls is False)
    )
    found[SECOND_WITHOUT_MAX_FLOW] = tuple(
        c.circuit_id for c in circuits if c.max_flow is None and floors[c.circuit_id]
    )
    return {blocker: concerned for blocker, concerned in found.items() if concerned}


def _second_reads(circuit: Circuit, device: SecondDevice) -> tuple[str | None, ...]:
    """What is read of the circuit beside the two entities written: nothing on EMS-ESP."""
    if device is SecondDevice.EMS_ESP:
        return ()
    return (circuit.second_present, circuit.second_active, circuit.second_read_back)


def circuit_blockers(
    installation: Installation,
    control: ControlOptions | None = None,
    signals: Collection[Signal] | Mapping[Signal, str] | None = None,
    named: Collection[str] = (),
) -> dict[str, tuple[str, ...]]:
    """What the circuits still lack for control, each blocker with the circuits it concerns, by
    their internal IDs. A circuit the boiler mixes: ``second_blockers``. Two or more
    fed straight from the boiler (W32): each says what its water is, or control stays refused, as
    before the question. Every circuit that gets the boiler's water unmixed says whether it feeds
    underfloor loops (I14.1; one of other automation once its mixer and its water are answered),
    and a floor needs its highest water temperature. Water of a circuit's own needs its curve or
    its temperature, and a floor of other automation needs water of its own."""
    circuits = installation.circuits
    if not circuits:
        return {"one_direct_circuit_only": ()}
    second = second_blockers(control, installation, signals, named)
    straight = [c for c in circuits if c.control is CircuitControl.UNMIXED_SHARED]
    unanswered = tuple(c.circuit_id for c in straight if c.water_choice is None)
    if len(straight) > 1 and unanswered:
        return {**second, CIRCUITS_WATER_NOT_ANSWERED: unanswered}
    # The floor of a circuit the boiler mixes is among ``second_blockers``.
    floors = {
        c.circuit_id: installation.unmixed_underfloor(c)
        for c in circuits
        if c.control is not CircuitControl.THROUGH_BOILER
    }
    # A circuit the boiler mixes that nothing here can set: its water is not asked for.
    unset = {
        cid
        for blocker in (SECOND_GATEWAY_FAULTY, SECOND_NOT_SETTABLE, SECOND_CONTROL_UNIT)
        for cid in second.get(blocker, ())
    }
    found = {
        "underfloor_not_answered": tuple(cid for cid, floor in floors.items() if floor is None),
        "underfloor_without_max_flow": tuple(
            c.circuit_id for c in circuits if floors.get(c.circuit_id) and c.max_flow is None
        ),
        CIRCUIT_WATER_INCOMPLETE: tuple(
            cid for cid in own_water(installation)[1] if cid not in unset
        ),
    }
    return second | {blocker: concerned for blocker, concerned in found.items() if concerned}


def _off_blockers(control: ControlOptions) -> list[str]:
    """Without heating writes, "off" is a low setpoint: it must stay clear of the lowest water
    temperature, or it would heat, or not show (P-43)."""
    if not control.loop.ch_writes and off_too_close_to_lowest(
        control.loop.off_setpoint, control.loop.control.limits.hard_min
    ):
        return ["off_setpoint_not_below_hard_min"]
    return []


def off_too_close_to_lowest(off_setpoint: float, lowest: float) -> bool:
    """P-43: "off" as a low setpoint must be at least ``OFF_BELOW_LOWEST_K`` below the lowest
    water temperature."""
    return off_setpoint > lowest - OFF_BELOW_LOWEST_K
