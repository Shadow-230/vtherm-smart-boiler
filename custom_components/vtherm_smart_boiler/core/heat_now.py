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
and at most ``RUNS_PER_DAY`` runs go in 24 hours: I14.18's budget of 10 writes. The owner's
limits of 2026-11-30 ("the heat-now limit must be there, and with a delay"): a return is tried
at most ``RETURN_TRIES`` times, ``RETURN_DELAY_S`` apart, then nothing more is written; a run
waits ``COOLDOWN_S`` after the last one ended.

Pure: when a run is offered, the raise, the budget, the cooldown, what a return does with what
the control and the boiler show, and when it looks again. Every number here is provisional, K4.
No Home Assistant imports.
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
# A return is tried at most 3 times in all — the run's own, a start's and the stop's alike, a
# restart counting on —, then nothing more is written and the repair issue names the value to
# set by hand: each try is a write the gateway may keep in its EEPROM (the owner, 2026-11-30:
# "we won't overdo it").
RETURN_TRIES = 3
# The wait between two tries, the same each time, counted from the start of the last: longer
# than a try's 2-minute confirmation window (``CONFIRM_WAIT_S``), so a slow confirmation is seen
# before the next try, not taken for a failure (the owner, 2026-11-30). A look that could write
# nothing — the entity and the boiler not known — waits as long, and is no try.
RETURN_DELAY_S = 180.0
# A return not done after this long raises its repair issue — at once when the last try fails.
ISSUE_AFTER_S = 300.0
# After a run ends, however it ends, the next waits this long: no presses one after another, and
# fewer writes to the gateway's EEPROM (the owner, 2026-11-30, "with a delay").
COOLDOWN_S = 1800.0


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


def raise_base(control: float | None, confirmed: float) -> float:
    """The setpoint a raise counts from (J4, 2026-11-30): the user's entity's own value where it
    agrees with the boiler's confirmed setpoint within ``TOLERANCE_K`` — a confirmed value can
    carry a fraction the entity does not (50.05 for 50), which the entity's grid would round up
    a whole step past the owner's raise —, else the confirmed setpoint."""
    if control is not None and abs(control - confirmed) <= TOLERANCE_K:
        return control
    return confirmed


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
    NOT_BACK = "not_back"  # the last run's tries are spent and its setpoint is not back
    LIMIT = "limit"
    COOLDOWN = "cooldown"  # the last run ended less than ``COOLDOWN_S`` ago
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


# I19.9: a run's start or end stored more than this after now is dropped at load — it comes from
# a clock that ran ahead and came back, and would refuse a run until then. One within it is a
# clock set back: kept, and it counts (``recent_runs``).
AHEAD_S = WINDOW_S


def far_ahead(at: float, now: float) -> bool:
    """I19.9: whether a stored time lies more than ``AHEAD_S`` after ``now``."""
    return at - now > AHEAD_S


def runs_left(runs: Iterable[float], now: float) -> int:
    return max(0, RUNS_PER_DAY - len(recent_runs(runs, now)))


def limit_until(runs: Iterable[float], now: float) -> float | None:
    """When a run is left again within the limit; ``None``: one is left now."""
    recent = recent_runs(runs, now)
    if len(recent) < RUNS_PER_DAY:
        return None
    return recent[len(recent) - RUNS_PER_DAY] + WINDOW_S


def cooldown_until(ended_at: float | None) -> float | None:
    """When the cooldown after the last run ends; ``None``: no run ended yet. A clock set back
    gives no wait back, as for the runs."""
    return None if ended_at is None else ended_at + COOLDOWN_S


def _waits(runs: Iterable[float], ended_at: float | None, now: float) -> list[tuple[float, int]]:
    """The limit's and the cooldown's ends still ahead, each with its rank: the limit first
    where both end together."""
    found = [(limit_until(runs, now), 1), (cooldown_until(ended_at), 0)]
    return [(at, rank) for at, rank in found if at is not None and at > now]


def possible_at(runs: Iterable[float], ended_at: float | None, now: float) -> float | None:
    """When a run is possible again as far as the limit and the cooldown go — the later of the
    two; ``None``: now."""
    waits = _waits(runs, ended_at, now)
    return max(waits)[0] if waits else None


def refusal(
    readings: Readings,
    *,
    tank: bool,
    has_control: bool,
    busy: bool,
    runs: Iterable[float],
    now: float,
    difference: float,
    unreturned: bool = False,
    ended_at: float | None = None,
) -> Refusal | None:
    """Why a run cannot start now, the first reason found; ``None``: it may. It needs a tank and
    the user's writable setpoint entity, no run under way, the last run's setpoint back
    (``unreturned``: its tries spent, it is not), a run left within the limit and
    ``COOLDOWN_S`` since the last run ended (``ended_at``) — of the two, the one that holds a
    run back longer is told —, the entity's value, the confirmed setpoint, the tank's
    temperature and whether a charge runs known — and, where its bit is mapped, hot water
    enabled —, the entity agreeing with the boiler, no charge running, the tank below its
    setpoint, and a raise that starts a charge by the switch-on difference taken
    (``difference``)."""
    r = readings
    if not tank:
        return Refusal.NO_TANK
    if not has_control:
        return Refusal.NO_CONTROL
    if busy:
        return Refusal.BUSY
    if unreturned:
        return Refusal.NOT_BACK
    waits = _waits(runs, ended_at, now)
    if waits:
        return Refusal.LIMIT if max(waits)[1] else Refusal.COOLDOWN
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
    WAIT = "wait"  # nothing known to judge by: looked at again later
    STOP = "stop"  # not back, and the tries are spent: nothing more is written


def tries_left(tries: int) -> int:
    """The return's tries left after ``tries``, out of ``RETURN_TRIES``."""
    return max(0, RETURN_TRIES - tries)


def return_step(
    control: float | None,
    confirmed: float | None,
    original: float,
    raised: float,
    *,
    sure: bool,
    tries: int = 0,
    written: bool = False,
    confirmed_mapped: bool = True,
) -> ReturnStep:
    """What a return does with what the user's entity (``control``) and the boiler's confirmed
    setpoint show. ``sure``: this run of the plugin wrote the raise — the original is then
    written back even where the entity shows it, as an entity reading the boiler's own value may
    not have taken the raise while the gateway keeps the value it was sent. Otherwise — a run cut
    short, found at the next start — only a value still raised is put back. A value the user set
    since is left as it is. ``written``: a return went through in this run of the plugin — once
    the boiler confirms it (``back``), late or not, it is done. ``tries``: the tries made so far;
    with none left, nothing more is written (``STOP``) until the value is seen back."""
    seen = shows(control, original, raised)
    boiler = shows(confirmed, original, raised)
    if seen is Shown.OTHER:
        return ReturnStep.LEFT
    if written and back(control, confirmed, original, confirmed_mapped=confirmed_mapped):
        return ReturnStep.DONE
    if seen is Shown.RAISED or boiler is Shown.RAISED:
        step = ReturnStep.WRITE
    elif seen is Shown.ORIGINAL:
        step = ReturnStep.WRITE if sure else ReturnStep.DONE
    elif sure or boiler is Shown.UNKNOWN:
        step = ReturnStep.WAIT
    else:
        step = ReturnStep.DONE if boiler is Shown.ORIGINAL else ReturnStep.LEFT
    if step in (ReturnStep.WRITE, ReturnStep.WAIT) and tries_left(tries) == 0:
        return ReturnStep.STOP
    return step


def next_look_in(last: float | None, now: float) -> float:
    """How long until a return looks again: ``RETURN_DELAY_S`` after the last look began
    (``last``) — a try's write, or a look that could write nothing —, less the time gone since;
    a clock set back waits no longer than ``RETURN_DELAY_S``."""
    gone = 0.0 if last is None else min(max(now - last, 0.0), RETURN_DELAY_S)
    return RETURN_DELAY_S - gone


def back(
    control: float | None, confirmed: float | None, original: float, *, confirmed_mapped: bool
) -> bool:
    """Whether the original is back after a return's write: the boiler confirms it — or, with no
    confirmed setpoint picked any more, the user's entity shows it."""
    shown = confirmed if confirmed_mapped else control
    return shown is not None and abs(shown - original) <= TOLERANCE_K
