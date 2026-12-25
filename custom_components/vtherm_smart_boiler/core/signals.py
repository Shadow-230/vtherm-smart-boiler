"""Boiler signals the user maps to entities, with their kind, plausible range and freshness."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

MINUTE = 60.0
HOUR = 3600.0


class SignalKind(StrEnum):
    """What a signal's value means."""

    BINARY = "binary"
    TEMPERATURE = "temperature"
    PERCENT = "percent"
    PRESSURE = "pressure"
    COUNTER = "counter"
    POWER = "power"  # W
    # A difference of temperatures, in kelvin: converted by its scale only, never its offset.
    TEMPERATURE_DIFFERENCE = "temperature_difference"


class Signal(StrEnum):
    """A boiler-side signal; each one comes from an entity the user picks."""

    FLAME = "flame"
    FLOW = "flow"
    RETURN = "return"
    MODULATION = "modulation"
    CH_SETPOINT = "ch_setpoint"
    DHW_ACTIVE = "dhw_active"
    PRESSURE = "pressure"
    FLUE_GAS = "flue_gas"
    OUTDOOR = "outdoor"
    ROOM_SETPOINT = "room_setpoint"
    ROOM_TEMPERATURE = "room_temperature"
    CH_ACTIVE = "ch_active"
    PUMP_RUNNING = "pump_running"
    GAS_METER = "gas_meter"
    # The boiler's electric power, e.g. from a plug that measures it: only a relay's proof that
    # the boiler heats (X8).
    BOILER_POWER = "boiler_power"
    # Boiler protection (Y1): the boiler's own low-water-pressure fault, and another fault the
    # boiler reports as stopping it (a lockout) — each optional, a binary sensor the user picks;
    # while either reads a known "on" for five minutes, control sends its usual "off". The
    # boiler's general fault indication gates both where they come from the OpenTherm Gateway,
    # which reads the fault details once per new fault and never after it clears (Q3.9).
    LOW_PRESSURE_FAULT = "low_pressure_fault"
    BOILER_LOCKOUT = "boiler_lockout"
    FAULT_INDICATION = "fault_indication"
    # I14.14: the boiler's own counts of unsuccessful burner starts (OpenTherm ID 113) and of a
    # flame signal too low (ID 114) — cumulative, optional; unstable ignition is judged by their
    # rises where either is mapped.
    FAILED_IGNITIONS = "failed_ignitions"
    FLAME_LOSSES = "flame_losses"
    # I14.20: hot water as the boiler runs it, each optional and only shown — the hot-water
    # temperature (OpenTherm ID 26: a tank's, or a combi's outlet), the boiler's hot-water
    # setpoint as it confirms it (ID 56), hot water enabled by the master (the thermostat or the
    # gateway: a status bit of ID 0), and the boiler's own switch-on difference, which no
    # OpenTherm ID carries (EMS-ESP's "hysteresis on").
    DHW_TEMPERATURE = "dhw_temperature"
    DHW_SETPOINT = "dhw_setpoint"
    DHW_ENABLED = "dhw_enabled"
    DHW_HYSTERESIS = "dhw_hysteresis"


# I14.19: how far a number must move before the history keeps it — a gateway reports its 0.01 °C
# jitter every few seconds, most of eight days' samples. Each well under what any judgement reads:
# the condensing threshold, the flow's rise, a falling pressure, the modulation's share. Flags and
# the gas meter (each step is gas) are kept whole.
HISTORY_BAND: Mapping[SignalKind, float] = MappingProxyType(
    {
        SignalKind.TEMPERATURE: 0.1,  # K
        SignalKind.TEMPERATURE_DIFFERENCE: 0.1,  # K
        SignalKind.PRESSURE: 0.02,  # bar
        SignalKind.PERCENT: 1.0,  # points
        SignalKind.POWER: 10.0,  # W
    }
)


@dataclass(frozen=True, slots=True)
class SignalSpec:
    """Static facts about a signal.

    ``low`` and ``high`` bound a plausible value; anything outside is treated as unknown. There is
    no age limit here: one freshness rule serves the monitor and control — a value is fresh while
    its entity is available and, where its source has earned an age limit (``core.freshness``),
    reported within it. A steady reading is not a stale one; many sources report only on change.

    ``link``: the signal is part of the boiler link — the connection sensor, and the link of
    water-temperature control, which needs it mapped (X8: no signal is required for the entry;
    a home with only a relay is monitored too).

    ``gateway_zero_unknown``: from an OpenTherm Gateway a 0 is unknown — it shows 0 after a
    reset until a real reading, and for good where the boiler never answers the ID (P-17,
    PB-21). Measured values only; a setpoint's 0 is a value.

    ``diagnostic``: nothing that acts or warns reads the signal by its age — not control, the
    boiler's protection, heat now or an alarm; it is only shown and counted. Its automatic
    freshness limit may then reach 12 h instead of 30 min (``core.freshness.signal_limit``, the
    owner's decision of 2026-12-06), so a count an automation polls hourly is not stale between
    its polls. A signal some such reader ages must not be one.
    """

    kind: SignalKind
    link: bool = False
    low: float | None = None
    high: float | None = None
    gateway_zero_unknown: bool = False
    diagnostic: bool = False

    def plausible(self, value: float) -> bool:
        """Whether a numeric value lies inside the plausible range. Not a number, or an
        infinite one, never does — an open bound included (I19.10)."""
        if not math.isfinite(value):
            return False
        if self.low is not None and value < self.low:
            return False
        return self.high is None or value <= self.high


SIGNAL_SPECS: dict[Signal, SignalSpec] = {
    Signal.FLAME: SignalSpec(SignalKind.BINARY, link=True),
    # Water below 0 °C is a broken sensor, not a heating circuit (PB-21).
    Signal.FLOW: SignalSpec(
        SignalKind.TEMPERATURE, link=True, low=0.0, high=110.0, gateway_zero_unknown=True
    ),
    Signal.RETURN: SignalSpec(
        SignalKind.TEMPERATURE, low=0.0, high=110.0, gateway_zero_unknown=True
    ),
    Signal.MODULATION: SignalSpec(SignalKind.PERCENT, low=0.0, high=100.0),
    Signal.CH_SETPOINT: SignalSpec(SignalKind.TEMPERATURE, low=0.0, high=100.0),
    Signal.DHW_ACTIVE: SignalSpec(SignalKind.BINARY),
    Signal.PRESSURE: SignalSpec(SignalKind.PRESSURE, low=0.0, high=6.0, gateway_zero_unknown=True),
    Signal.FLUE_GAS: SignalSpec(
        SignalKind.TEMPERATURE, low=-20.0, high=300.0, gateway_zero_unknown=True
    ),
    Signal.OUTDOOR: SignalSpec(
        SignalKind.TEMPERATURE, low=-60.0, high=60.0, gateway_zero_unknown=True
    ),
    Signal.ROOM_SETPOINT: SignalSpec(SignalKind.TEMPERATURE, low=0.0, high=40.0),
    # Only shown: a wired thermostat's room temperature.
    Signal.ROOM_TEMPERATURE: SignalSpec(
        SignalKind.TEMPERATURE, low=-10.0, high=50.0, gateway_zero_unknown=True, diagnostic=True
    ),
    Signal.CH_ACTIVE: SignalSpec(SignalKind.BINARY),
    Signal.PUMP_RUNNING: SignalSpec(SignalKind.BINARY),
    Signal.GAS_METER: SignalSpec(SignalKind.COUNTER, low=0.0),
    Signal.BOILER_POWER: SignalSpec(SignalKind.POWER, low=0.0, high=100000.0),
    # Not part of the boiler link (X2): a fault signal gone or stale is no fault.
    Signal.LOW_PRESSURE_FAULT: SignalSpec(SignalKind.BINARY),
    Signal.BOILER_LOCKOUT: SignalSpec(SignalKind.BINARY),
    Signal.FAULT_INDICATION: SignalSpec(SignalKind.BINARY),
    # u16 counters (OpenTherm IDs 113/114). Their 0 is a reading, from a gateway too: many a
    # boiler's count is a true 0, which as unknown would leave the signal unavailable for good.
    # A gateway's 0 after its reset, then the count again, is told apart where it is judged
    # (``core.alarms.counter_rises``: only what lies above the count before the fall counts; a
    # count that starts again at the boiler counts whole).
    # Diagnostic: the alarm reads their rises from the history, never their age.
    Signal.FAILED_IGNITIONS: SignalSpec(SignalKind.COUNTER, low=0.0, high=65535.0, diagnostic=True),
    Signal.FLAME_LOSSES: SignalSpec(SignalKind.COUNTER, low=0.0, high=65535.0, diagnostic=True),
    # I14.20: measured, so a gateway's 0 is unknown; no hot-water setpoint lies below 10 °C (a
    # gateway shows 0 where the boiler was never asked). The switch-on difference may be given
    # below the setpoint as a negative number (EMS-ESP).
    Signal.DHW_TEMPERATURE: SignalSpec(
        SignalKind.TEMPERATURE, low=0.0, high=100.0, gateway_zero_unknown=True
    ),
    Signal.DHW_SETPOINT: SignalSpec(SignalKind.TEMPERATURE, low=10.0, high=95.0),
    Signal.DHW_ENABLED: SignalSpec(SignalKind.BINARY),
    Signal.DHW_HYSTERESIS: SignalSpec(SignalKind.TEMPERATURE_DIFFERENCE, low=-30.0, high=30.0),
}

# The boiler link's signals: water-temperature control needs them mapped (``no_flame_signal``,
# ``no_flow_signal``), the connection sensor judges them. Optional for the entry (X8).
LINK_SIGNALS: frozenset[Signal] = frozenset(
    signal for signal, spec in SIGNAL_SPECS.items() if spec.link
)

# The order the form asks for the signals in, which is also their precedence: one entity feeds
# one signal only (X5.2, P-16; which pairs may share one is empty in 0.2.2 — provisional, K4),
# and where stored options map one entity to several, the first here keeps it and the later ones
# are dropped. A shared entity would otherwise, e.g., never let hot water be told apart from
# heating ("flame on, heating off").
SIGNAL_PRECEDENCE: tuple[Signal, ...] = (
    Signal.FLAME,
    Signal.FLOW,
    Signal.RETURN,
    Signal.MODULATION,
    Signal.DHW_ACTIVE,
    # I14.20: the boiler's hot water, with its "active" above.
    Signal.DHW_TEMPERATURE,
    Signal.DHW_SETPOINT,
    Signal.DHW_ENABLED,
    Signal.DHW_HYSTERESIS,
    Signal.PRESSURE,
    Signal.OUTDOOR,
    Signal.CH_SETPOINT,
    Signal.CH_ACTIVE,
    Signal.PUMP_RUNNING,
    Signal.FLUE_GAS,
    Signal.GAS_METER,
    Signal.BOILER_POWER,
    Signal.ROOM_SETPOINT,
    Signal.ROOM_TEMPERATURE,
    # Y1: the low-pressure fault before the lockout; one entity for both keeps the first.
    Signal.LOW_PRESSURE_FAULT,
    Signal.BOILER_LOCKOUT,
    Signal.FAULT_INDICATION,
    Signal.FAILED_IGNITIONS,  # I14.14
    Signal.FLAME_LOSSES,
)

# How near 0 °C the gateway's last outdoor reading must be for its next 0.0 to be a reading
# (PB-21, M1; provisional, K4).
GATEWAY_OUTDOOR_ZERO_NEAR_K = 2.0


@dataclass
class GatewayOutdoor:
    """The OpenTherm Gateway's outdoor temperature through its zero rule (PB-21, M1). The
    gateway shows 0 after a reset and for good where the boiler never answers the ID, but a
    boiler reporting whole or half degrees also reads exactly 0 for hours at freezing. A 0.0
    is a reading only right after a known reading within ``GATEWAY_OUTDOOR_ZERO_NEAR_K`` of 0
    (an accepted 0 included); with no reading yet in this run, after one farther away, or
    after an unknown state (unavailable, missing, implausible — the trace of an outage or a
    reset) it is unknown. A gateway reset whose entity never goes unknown is not traced: its 0
    after a reading near 0 counts, at most that margin off. ``last``: the last value read."""

    last: float | None = None

    def read(self, value: float | None) -> float | None:
        """The reading for ``value`` (the entity's parsed value, its 0 kept as 0)."""
        if value == 0.0 and (self.last is None or abs(self.last) > GATEWAY_OUTDOOR_ZERO_NEAR_K):
            value = None
        self.last = value
        return value


def history_band(signal: Signal) -> float:
    """I14.19: the band a signal's history keeps a change past (0: every change)."""
    return HISTORY_BAND.get(SIGNAL_SPECS[signal].kind, 0.0)
