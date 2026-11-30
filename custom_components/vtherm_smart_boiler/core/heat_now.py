"""A built-in "heat now" for a tank (I14.21, the owner's decision of 2026-11-30).

OpenTherm has no "charge the tank now". The boiler charges its tank by its own setpoint and
switch-on difference: it starts once the tank falls that far below the setpoint. A run raises the
setpoint through the user's own entity to the setpoint + the switch-on difference + 1 K — the
tank is then below the boiler's start point —, waits for the charge to start, at most 3 minutes,
waits 15 seconds more and puts the setpoint back; the boiler follows its setpoint live, so it
charges on to the original one. This is the owner's own script (2026-11-30), with the setpoint
surely put back.

A gateway keeps the hot-water setpoint in memory that wears with writes — the OTGW stores every
``SW=`` in its EEPROM (``research/2026-11-29-i14-dhw-and-otgw-facts.md``) — so a run writes twice
and at most ``RUNS_PER_DAY`` runs go in 24 hours: I14.18's budget of 10 writes.

Pure: when a run is offered, the raise, the budget, and what a return does with what the control
and the boiler show. Every number here is provisional, K4. No Home Assistant imports.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

# The owner's margin above the switch-on difference: the tank is then 1 K below the boiler's
# start point, whatever its reading's rounding.
STEP_K = 1.0
# The switch-on difference where neither the boiler's entity nor the last charges give it:
# EMS-ESP's default "hysteresis on", `dhw.hyston` −5 (research/2026-11-30-i14-20-dhw-facts.md).
# Cautious: a boiler whose own difference is larger does not start, and the run only puts the
# setpoint back — two writes, no harm.
DEFAULT_DIFFERENCE_K = 5.0
WAIT_FOR_CHARGE_S = 180.0  # the owner's script: at most 3 minutes for the charge to start
PAUSE_S = 15.0  # the owner's script: 15 seconds more once it started
RUNS_PER_DAY = 5  # two writes each: I14.18's 10 writes in 24 hours
WINDOW_S = 24 * 3600.0
# The page's own check of a setpoint change (I14.20): matched within 0.5 K, "not confirmed" after
# two minutes.
TOLERANCE_K = 0.5
CONFIRM_WAIT_S = 120.0
# A raise smaller than this could not be told from the original within the tolerance.
MIN_RAISE_K = 2 * TOLERANCE_K
# A return not done is tried again every minute; after a few minutes a repair issue says so.
RETRY_S = 60.0
ISSUE_AFTER_S = 300.0


class DifferenceSource(StrEnum):
    """Where the switch-on difference a raise uses comes from."""

    ENTITY = "entity"  # the boiler's own, the entity the user picked
    OBSERVED = "observed"  # what the last charges show (``core.hot_water.start_difference``)
    DEFAULT = "default"  # neither: ``DEFAULT_DIFFERENCE_K``


@dataclass(frozen=True, slots=True)
class Difference:
    kelvin: float
    source: DifferenceSource


def switch_on_difference(entity: float | None, observed: float | None) -> Difference:
    """The boiler's switch-on difference as its entity reports it (EMS-ESP's is negative), else
    the one the last charges show, else ``DEFAULT_DIFFERENCE_K``."""
    if entity is not None:
        return Difference(abs(entity), DifferenceSource.ENTITY)
    if observed is not None:
        return Difference(observed, DifferenceSource.OBSERVED)
    return Difference(DEFAULT_DIFFERENCE_K, DifferenceSource.DEFAULT)


def raise_target(setpoint: float, difference: float) -> float:
    """The owner's raise: the setpoint + the switch-on difference + ``STEP_K``."""
    return setpoint + difference + STEP_K


def grid_up(value: float, step: float, base: float, high: float) -> float:
    """``value`` up to the next point of the entity's grid (``base`` + n * ``step``), never past
    ``high``; without a step, ``value`` itself within ``high``."""
    if step > 0:
        value = base + math.ceil((value - base) / step - 1e-9) * step
    return min(round(value, 6), high)


class Refusal(StrEnum):
    """Why a run cannot start now, each told in plain words on the page and by the action."""

    NO_TANK = "no_tank"
    NO_CONTROL = "no_control"
    BUSY = "busy"  # a run is under way, or the last one's setpoint is still being put back
    LIMIT = "limit"
    CONTROL_UNAVAILABLE = "control_unavailable"
    SETPOINT_UNKNOWN = "setpoint_unknown"
    TEMPERATURE_UNKNOWN = "temperature_unknown"
    CHARGE_UNKNOWN = "charge_unknown"
    ENABLED_UNKNOWN = "enabled_unknown"
    HOT_WATER_OFF = "hot_water_off"
    NOT_CONFIRMED = "not_confirmed"  # a change of the setpoint still waits for the boiler
    CHARGING = "charging"
    TANK_WARM = "tank_warm"
    NO_ROOM = "no_room"  # the entity's maximum leaves no raise that would start a charge
    NOT_SAVED = "not_saved"  # the value to put back could not be stored first


@dataclass(frozen=True, slots=True)
class Readings:
    """What a run is judged by, each ``None`` where not known — or, for the boiler's readings,
    not fresh. ``control``: the user's setpoint entity's value; ``raised``: the value it would
    take for the raise, on its grid and within its bounds; ``setpoint``: the setpoint the boiler
    confirms; ``temperature``: the tank's; ``charging``: the boiler heats hot water now;
    ``enabled``: hot water enabled, where its bit is mapped. Temperatures in °C."""

    control: float | None
    raised: float | None
    setpoint: float | None
    temperature: float | None
    charging: bool | None
    enabled: bool | None
    enabled_mapped: bool


def recent_runs(runs: Iterable[float], now: float) -> tuple[float, ...]:
    """The runs that count against the limit at ``now``: those of the last 24 hours, and any
    stamped later than ``now`` — a clock set back gives no run back."""
    return tuple(sorted(t for t in runs if now - t < WINDOW_S))


def runs_left(runs: Iterable[float], now: float) -> int:
    return max(0, RUNS_PER_DAY - len(recent_runs(runs, now)))


def refusal(
    readings: Readings,
    *,
    tank: bool,
    has_control: bool,
    busy: bool,
    runs: Iterable[float],
    now: float,
    difference: float,
) -> Refusal | None:
    """Why a run cannot start now, the first reason found; ``None``: it may. It needs a tank and
    the user's writable setpoint entity, no run under way, a run left within the limit, the
    entity's value, the confirmed setpoint, the tank's temperature and whether a charge runs
    known — and, where its bit is mapped, hot water enabled —, the entity agreeing with the
    boiler, no charge running, the tank below its setpoint, and a raise that starts a charge by
    the switch-on difference taken (``difference``)."""
    r = readings
    if not tank:
        return Refusal.NO_TANK
    if not has_control:
        return Refusal.NO_CONTROL
    if busy:
        return Refusal.BUSY
    if runs_left(runs, now) == 0:
        return Refusal.LIMIT
    if r.control is None:
        return Refusal.CONTROL_UNAVAILABLE
    if r.setpoint is None:
        return Refusal.SETPOINT_UNKNOWN
    if r.temperature is None:
        return Refusal.TEMPERATURE_UNKNOWN
    if r.charging is None:
        return Refusal.CHARGE_UNKNOWN
    if r.enabled_mapped and r.enabled is None:
        return Refusal.ENABLED_UNKNOWN
    if r.enabled is False:
        return Refusal.HOT_WATER_OFF
    if r.raised is None:  # the entity's bounds or unit not known
        return Refusal.CONTROL_UNAVAILABLE
    if abs(r.control - r.setpoint) > TOLERANCE_K:
        return Refusal.NOT_CONFIRMED
    if r.charging:
        return Refusal.CHARGING
    if r.temperature >= r.setpoint:
        return Refusal.TANK_WARM
    if r.raised - r.control < MIN_RAISE_K or r.raised - difference <= r.temperature:
        return Refusal.NO_ROOM
    return None


class Shown(StrEnum):
    """What an entity shows against a run's two values."""

    RAISED = "raised"
    ORIGINAL = "original"
    OTHER = "other"  # neither: someone changed it
    UNKNOWN = "unknown"


def shows(value: float | None, original: float, raised: float) -> Shown:
    if value is None:
        return Shown.UNKNOWN
    if abs(value - raised) <= TOLERANCE_K:
        return Shown.RAISED
    if abs(value - original) <= TOLERANCE_K:
        return Shown.ORIGINAL
    return Shown.OTHER


class ReturnStep(StrEnum):
    """What a return does now."""

    WRITE = "write"  # write the original value back
    DONE = "done"  # nothing raised is left to see
    LEFT = "left"  # the user changed the setpoint since: left as they set it
    WAIT = "wait"  # nothing known to judge by: tried again later


def return_step(
    control: float | None, confirmed: float | None, original: float, raised: float, *, sure: bool
) -> ReturnStep:
    """What a return does with what the user's entity (``control``) and the boiler's confirmed
    setpoint show. ``sure``: this run of the plugin wrote the raise — the original is then
    written back even where the entity shows it, as an entity reading the boiler's own value may
    not have taken the raise while the gateway keeps the value it was sent. Otherwise — a run cut
    short, found at the next start — only a value still raised is put back. A value the user set
    since is left as it is."""
    seen = shows(control, original, raised)
    boiler = shows(confirmed, original, raised)
    if seen is Shown.OTHER:
        return ReturnStep.LEFT
    if seen is Shown.RAISED or boiler is Shown.RAISED:
        return ReturnStep.WRITE
    if seen is Shown.ORIGINAL:
        return ReturnStep.WRITE if sure else ReturnStep.DONE
    if sure or boiler is Shown.UNKNOWN:
        return ReturnStep.WAIT
    return ReturnStep.DONE if boiler is Shown.ORIGINAL else ReturnStep.LEFT


def back(
    control: float | None, confirmed: float | None, original: float, *, confirmed_mapped: bool
) -> bool:
    """Whether the original is back after a return's write: the boiler confirms it — or, with no
    confirmed setpoint picked any more, the user's entity shows it."""
    shown = confirmed if confirmed_mapped else control
    return shown is not None and abs(shown - original) <= TOLERANCE_K
