"""Alarms and early warnings — information in the monitor; only the boiler's own fault stops
heating (boiler protection, below).

Alarms look at the current state, with hysteresis so they do not flap: water pressure below the
"add water" threshold the user took from the boiler's manual (none by default) or too high, flue
gas too hot, starts too frequent, ignition unstable, a circuit's water too hot for its maximum
(decision 10). Early warnings compare a recent window with a baseline window: pressure falling,
with the water temperature taken into account; the flue gas running hotter above the return (a
fouling heat exchanger); the CH hysteresis drifting.

Unknown inputs (S-16, the review's question 9): an alarm judged from a known input is known at
that moment (``known_at``). One whose input is unknown, or which cannot be judged, keeps its last
known state for ``UNKNOWN_HOLD_S`` (reason ``held``), then is unknown (``active is None``) with
the reason it cannot be judged; with nothing known before, unknown at once — never "OK". An
unknown value never raises an alarm, never completes a hold and never hands back. A banded alarm
reaches its alarm level only after ``ALARM_HOLD_S`` of known readings beyond the alarm limit
(decision 7); the warning level shows at once.

Boiler protection (a stated exception of principle 12): while the boiler itself reports a fault
that stops it — its own low-water-pressure fault, or another fault the user maps as stopping it —
for ``BOILER_FAULT_HOLD_S``, control sends its usual "off", with no hand-back and no latch, and
heats again in the step every mapped fault reads off, unknown or unavailable (SB-31). On the
OpenTherm Gateway a fault flag counts only while the boiler's general fault indication reads "on"
too: the gateway reads the fault details once per new fault and never again after it clears
(Q3.9).
"""

from __future__ import annotations

import statistics
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from itertools import pairwise

from .cycles import ClassifiedBurn
from .installation import Circuit
from .metrics import CH_KINDS
from .readings import READING_TOLERANCE_K, ZONE_OPEN, ZoneState
from .series import Series, duration_where, known_duration
from .vt_safety import OutdoorSilence

MIN = 60.0
HOUR = 3600.0
DAY = 86400.0
# S-16, question 9: an alarm that cannot judge keeps its last known state this long, then shows
# unknown (provisional, K4).
UNKNOWN_HOLD_S = HOUR
# Decision 7: a banded alarm's alarm level counts once held this long with known readings
# (provisional, K4); the notifications and the fault stop wait as long.
ALARM_HOLD_S = 5 * MIN
# Reasons an alarm shows (translation keys): held through a gap, and why it cannot be judged.
HELD = "held"
UNKNOWN_INPUT = "unknown_input"
HOT_WATER_UNKNOWN = "hot_water_unknown"
HOT_WATER = "hot_water"  # hot water runs now: an alarm its run would mislead is not judged
CIRCUIT_OWN_WAY = "circuit_own_way"  # a circuit of other automation takes the water its own way
NO_ZONE_DATA = "no_zone_data"


class AlarmKind(StrEnum):
    PRESSURE_LOW = "pressure_low"
    PRESSURE_HIGH = "pressure_high"
    FLUE_GAS_HIGH = "flue_gas_high"
    FREQUENT_STARTS = "frequent_starts"
    UNSTABLE_IGNITION = "unstable_ignition"
    PRESSURE_FALLING = "pressure_falling"
    FLUE_GAS_RISING = "flue_gas_rising"
    HYSTERESIS_DRIFT = "hysteresis_drift"
    LOW_FLOW = "low_flow"
    CIRCUIT_TOO_HOT = "circuit_too_hot"
    OUTDOOR_SILENT = "outdoor_silent"  # W21: VT gets nothing new from its outdoor sensor


class Level(StrEnum):
    WARNING = "warning"
    ALARM = "alarm"


# I31.10: the window a trend lacked samples in — the recent one (its length in ``hours``) or the
# baseline, days 4 to 8 before.
RECENT_WINDOW = "recent"
BASELINE_WINDOW = "baseline"


@dataclass(frozen=True, slots=True)
class Shortfall:
    """I31.10: what a trend lacked to be judged — the window short of samples, how many it had
    and how many it needs; ``hours``: the recent window's length, ``None`` for the baseline."""

    window: str
    samples: int
    needed: int
    hours: float | None = None


@dataclass(frozen=True, slots=True)
class Alarm:
    kind: AlarmKind
    active: bool | None  # ``None``: it cannot be judged, and its hold is over (S-16)
    level: Level | None = None
    value: float | None = None
    limit: float | None = None
    reason: str | None = None  # why it cannot be judged, why it does not apply, or ``held``
    since: float | None = None  # when its condition began (a level or a warning that waits)
    known_at: float | None = None  # when it was last judged from a known input
    # I13.5: what a trend compared — the hysteresis drift's last day (``LAST_DAY``) or its
    # weeks of daily medians (``WEEKS``); ``None`` for any other alarm.
    basis: str | None = None
    # I31.10: a trend that cannot be judged for too few samples — which window and how many.
    shortfall: Shortfall | None = None
    # The low-flow warning's second clock alone: whether the burner burns in the phase that runs
    # (``None``: not known), and since when that phase lasts.
    burning: bool | None = None
    phase_since: float | None = None


def settle(alarm: Alarm, previous: Alarm | None, now: float) -> Alarm:
    """S-16: an alarm judged now (``active`` known) is known now. One that cannot be judged
    (``active is None``, its reason saying why) keeps the last known state for
    ``UNKNOWN_HOLD_S`` after it was last known — reason ``held``, and whatever it was waiting
    for starts again (``since``) — then is unknown; with nothing known before, unknown at once.
    A moment known later than now (the clock set back) is held. A held trend says what it lacks
    now (I31.10)."""
    if alarm.active is not None:
        return replace(alarm, known_at=now)
    known_at = None if previous is None else previous.known_at
    if (
        previous is not None
        and previous.active is not None
        and known_at is not None
        and now - known_at < UNKNOWN_HOLD_S
    ):
        return replace(previous, reason=HELD, since=None, shortfall=alarm.shortfall)
    return replace(alarm, known_at=known_at)


@dataclass(frozen=True, slots=True)
class Band:
    """Warning and alarm limits; ``rising`` means the danger is above the limits.

    An active alarm clears only once the value is back past the warning limit by
    ``hysteresis``. A ``None`` limit switches that level off.
    """

    warning: float | None
    alarm: float | None
    rising: bool
    hysteresis: float


# "Add water" (Y1): one optional threshold the user takes from the boiler's manual — none by
# default, replacing 0.2.1's 1.0 / 0.7 bar — cleared 0.1 bar above it; 0.1 to 2.0 bar.
ADD_WATER_HYSTERESIS_BAR = 0.1
ADD_WATER_RANGE_BAR = (0.1, 2.0)
# The high pressure (decision 13 of 0.2.3, SB-18): no limits by default, as "add water" — the
# user enters them below the safety valve's rating, read on the valve itself (often 3 bar in
# Europe, about 2.1 bar in North America: no one default fits); a level clears 0.1 bar below.
PRESSURE_HIGH_HYSTERESIS_BAR = 0.1
# Flue gas of a condensing boiler; a non-condensing boiler runs far hotter and has no default.
# The warning at 90 °C: a healthy condensing boiler's flue gas reaches 77–86 °C at full power with
# 80/60 °C water (Vaillant ecoTEC plus technical data), so 85 °C warned on a sound boiler; the
# user's own value is the datasheet's flue temperature at full power with 80/60 °C water +
# ``FLUE_GAS_DATASHEET_MARGIN_K``. The alarm at 100 °C: plastic flues are class T120 (EN 14471),
# and a maker's flue limiter trips at 110 °C (Wolf). The owner's decision of 2026-11-30.
FLUE_GAS_WARNING_C = 90.0
FLUE_GAS_CONDENSING_BAND = Band(
    warning=FLUE_GAS_WARNING_C, alarm=100.0, rising=True, hysteresis=5.0
)
FLUE_GAS_DATASHEET_MARGIN_K = 5.0


def pressure_high_band(warning: float | None, alarm: float | None) -> Band | None:
    """The high-pressure band from the user's limits — either may be missing, and that level is
    off; ``None`` without either: no high-pressure alarm at all."""
    if warning is None and alarm is None:
        return None
    return Band(warning, alarm, rising=True, hysteresis=PRESSURE_HIGH_HYSTERESIS_BAR)


def add_water_band(threshold: float) -> Band:
    """The "add water" band: its one level at the user's threshold, below which the pressure
    is too low; it clears ``ADD_WATER_HYSTERESIS_BAR`` above it."""
    return Band(warning=None, alarm=threshold, rising=False, hysteresis=ADD_WATER_HYSTERESIS_BAR)


def banded_alarm(
    kind: AlarmKind, value: float | None, band: Band, previous: Alarm | None, now: float
) -> Alarm:
    """Level of a value against a band. The warning level shows at once; the alarm level once
    the value has stayed beyond the alarm limit for ``ALARM_HOLD_S`` of known readings
    (``since``: the run began) — a gap restarts the count. An active level clears only once the
    value is past its limit by the hysteresis — from alarm to warning as from warning to none
    (P64). An unknown value keeps what was known, hysteresis included, for ``UNKNOWN_HOLD_S``,
    then the alarm is unknown (``settle``)."""
    if value is None:
        return settle(Alarm(kind, None, reason=UNKNOWN_INPUT), previous, now)
    prior = previous if previous is not None and previous.active is not None else None

    def beyond(limit: float | None) -> bool:
        if limit is None:
            return False
        return value > limit if band.rising else value < limit

    def released(limit: float) -> float:
        return limit - band.hysteresis if band.rising else limit + band.hysteresis

    was_alarm = prior is not None and prior.active is True and prior.level is Level.ALARM
    if beyond(band.alarm):
        since = now
        if prior is not None and prior.since is not None and prior.since <= now:
            since = prior.since  # a clock set back starts the count again now (C9)
        if was_alarm or now - since >= ALARM_HOLD_S:
            return Alarm(kind, True, Level.ALARM, value, band.alarm, since=since, known_at=now)
        if band.warning is not None:  # waiting for the alarm level: the warning meanwhile
            return Alarm(kind, True, Level.WARNING, value, band.warning, since=since, known_at=now)
        return Alarm(kind, False, None, value, band.alarm, since=since, known_at=now)
    if was_alarm and band.alarm is not None and beyond(released(band.alarm)):
        return Alarm(kind, True, Level.ALARM, value, band.alarm, known_at=now)
    if beyond(band.warning):
        return Alarm(kind, True, Level.WARNING, value, band.warning, known_at=now)
    was_active = prior is not None and prior.active is True
    if was_active and band.warning is not None and beyond(released(band.warning)):
        return Alarm(kind, True, Level.WARNING, value, band.warning, known_at=now)
    return Alarm(kind, False, None, value, known_at=now)


def pressure_alarms(
    value: float | None,
    add_water_below: float | None,
    high: Band | None,
    previous: Mapping[AlarmKind, Alarm],
    now: float,
) -> dict[AlarmKind, Alarm]:
    """The water pressure's alarms: "add water" only with the user's threshold, and the high
    pressure only with the user's limits (none by default: no such alarm at all; decision 13).
    Both only inform: heating stops only while the boiler itself reports a fault that stops
    it."""
    alarms: dict[AlarmKind, Alarm] = {}
    if add_water_below is not None:
        low = AlarmKind.PRESSURE_LOW
        band = add_water_band(add_water_below)
        alarms[low] = banded_alarm(low, value, band, previous.get(low), now)
    if high is not None:
        high_kind = AlarmKind.PRESSURE_HIGH
        alarms[high_kind] = banded_alarm(high_kind, value, high, previous.get(high_kind), now)
    return alarms


# Frequent starts within one hour: the alarm (its level ``alarm``). A boiler keeps an anti-cycling
# time after each heating burn; with burns of ``ANTI_CYCLING_BURN_MIN`` it can start at most
# 60 ÷ (that time + 2 min) times an hour — 12 with the 3 minutes most makers set (Bosch,
# Buderus, Worcester, Baxi, Navien). So 12 is the default, and where the user gives the boiler's
# own time the limit follows it (Wolf's 7 min: 6.7; Vaillant's 20 min: 2.7), never above 12: a
# shorter time does not make more starts fine (scope principle 14). The owner's decision of
# 2026-11-30, from the makers' manuals (research/2026-11-30-deep-monitor-values.md §1).
DEFAULT_FREQUENT_STARTS_PER_HOUR = 12
ANTI_CYCLING_BURN_MIN = 2.0
ANTI_CYCLING_RANGE_MIN = (0.0, 60.0)  # the field's bounds: Vaillant's 2–60 min covers the others'
# More starts than 6 an hour over the last 3 h is a warning: gas boilers' TPI design value (BRE
# 2017; the hour in 6 periods, EST 2010) and the US trade rule; a convention, not a harm
# threshold (the user's decision of 2026-11-17, kept on 2026-11-30).
SUSTAINED_STARTS_PER_HOUR = 6
SUSTAINED_S = 3 * HOUR
DEFAULT_UNSTABLE_BURN_S = 60.0
# Unstable ignition from burns (the owner's decision of 2026-11-30): more than this many heating
# burns under a minute in one call for heat — 3 or more, a lockout's worth of tries (3 to 5 on
# Ideal, Worcester, Baxi, Remeha boilers; 3 under ANSI Z21.13). Weak evidence: no study names
# sub-minute burns as an ignition symptom. Without the call known, within
# ``UNSTABLE_CLUSTER_S`` of the first such burn's start (the plugin's choice).
UNSTABLE_BURNS_PER_CALL = 2
UNSTABLE_CLUSTER_S = 15 * MIN
# I14.14: with the boiler's own counters (OpenTherm IDs 113 unsuccessful burner starts, 114 flame
# signal too low) mapped, unstable ignition is judged by their rises instead. The alarm: more than
# this on either in a day — 3 or more, one lockout's tries on a 3-try boiler; where the user gives
# the boiler's tries before a lockout, more than that less one. A warning: a rise on
# ``COUNTER_RISE_DAYS`` or more of the last ``COUNTER_WEEK_DAYS`` days — a boiler logged 4
# lockouts in 7 weeks before delayed ignitions blew its flue apart (Technical Safety BC 2021). A
# fall — a reset, a wrap — counts nothing. The owner's decision of 2026-11-30.
COUNTER_RISES_PER_DAY = 2
IGNITION_TRIES_RANGE = (1, 10)  # the field's bounds: makers use 3 to 5
COUNTER_RISE_DAYS = 2
COUNTER_WEEK_DAYS = 7
# A gateway shows 0 from its start until the boiler first answers. Where all that is known of a
# count opens with a 0 shorter than this, the count it comes to is the first one, not a rise: a
# gateway just added would else raise the alarm with the boiler's count of years (provisional).
OPENING_ZERO_S = HOUR
# What a count judged (``Alarm.basis``): the burns in one call, a day's rises, the week's days.
CALL = "call"
WEEK = "week"
# P-82: a count alarm clears only at its limit minus this (provisional, K4).
COUNT_CLEAR_MARGIN = 2
# Y1: a count is judged only with the flame known for this share of its window (provisional,
# K4); otherwise it cannot be judged.
KNOWN_SHARE = 0.5
# P-81: a short burn that ends with the flow within this of the CH setpoint then in force ended
# on the boiler's own hysteresis, not on a lost flame (provisional, K4).
SETPOINT_REACHED_K = 2.0


def _count_alarm(
    kind: AlarmKind,
    count: int,
    limit: int,
    previous: Alarm | None,
    now: float,
    basis: str | None = None,
    level: Level = Level.WARNING,
) -> Alarm:
    """A count above ``limit`` raises it at ``level``; once raised on the same ``basis``, it
    clears only at ``limit`` minus ``COUNT_CLEAR_MARGIN`` (P-82), and never lower than 0: at the
    smallest limits it clears at 0 rather than never (PB-63)."""
    was = previous is not None and previous.active is True and previous.basis == basis
    active = count > limit or (was and count > max(0, limit - COUNT_CLEAR_MARGIN))
    shown = level if active else None
    alarm = Alarm(kind, active, shown, float(count), float(limit), basis=basis)
    return settle(alarm, previous, now)


def _flame_unknown(known_s: float | None, window_s: float) -> bool:
    """The flame known for less than ``KNOWN_SHARE`` of the window: the count cannot be judged.
    ``None``: not told — judged."""
    return known_s is not None and known_s < KNOWN_SHARE * window_s


def _seen_starts(burns: Sequence[ClassifiedBurn], now: float, window_s: float) -> int:
    return sum(1 for b in burns if b.burn.start_seen and now - window_s <= b.burn.start < now)


def starts_limit(anti_cycling_min: float | None) -> float:
    """The frequent-starts alarm's limit, starts in one hour: ``DEFAULT_FREQUENT_STARTS_PER_HOUR``,
    or, with the boiler's anti-cycling time given, 60 ÷ (that time + ``ANTI_CYCLING_BURN_MIN``)
    to a tenth — never above the default."""
    if anti_cycling_min is None:
        return float(DEFAULT_FREQUENT_STARTS_PER_HOUR)
    follows = round(60.0 / (max(0.0, anti_cycling_min) + ANTI_CYCLING_BURN_MIN), 1)
    return min(float(DEFAULT_FREQUENT_STARTS_PER_HOUR), follows)


def frequent_starts(
    burns: Iterable[ClassifiedBurn],
    now: float,
    limit: float = DEFAULT_FREQUENT_STARTS_PER_HOUR,
    previous: Alarm | None = None,
    known_s: float | None = None,
    sustained_known_s: float | None = None,
) -> Alarm:
    """Seen starts in the last hour above ``limit`` (``starts_limit``): the alarm, showing the
    count against the limit; else more than ``SUSTAINED_STARTS_PER_HOUR`` an hour over the last
    ``SUSTAINED_S``: a warning, showing the hourly mean against it (K4). Each clears
    ``COUNT_CLEAR_MARGIN`` starts below its bar (P-82). ``known_s`` / ``sustained_known_s``: the
    seconds of the hour / of the 3 h the flame was known — under half of the hour, nothing is
    judged; under half of the 3 h, only the hour is."""
    kind = AlarmKind.FREQUENT_STARTS
    if _flame_unknown(known_s, HOUR):
        return settle(Alarm(kind, None, limit=float(limit), reason=UNKNOWN_INPUT), previous, now)
    seen = list(burns)
    hour = _seen_starts(seen, now, HOUR)
    was = previous is not None and previous.active is True
    was_alarm = was and previous is not None and previous.level is Level.ALARM
    if hour > limit or (was_alarm and hour > max(0, limit - COUNT_CLEAR_MARGIN)):
        return settle(Alarm(kind, True, Level.ALARM, float(hour), float(limit)), previous, now)
    if not _flame_unknown(sustained_known_s, SUSTAINED_S):
        sustained = _seen_starts(seen, now, SUSTAINED_S)
        bar = round(SUSTAINED_STARTS_PER_HOUR * SUSTAINED_S / HOUR)
        if sustained > bar or (was and sustained > max(0, bar - COUNT_CLEAR_MARGIN)):
            mean = sustained * HOUR / SUSTAINED_S
            per_hour = float(SUSTAINED_STARTS_PER_HOUR)
            return settle(Alarm(kind, True, Level.WARNING, mean, per_hour), previous, now)
    return settle(Alarm(kind, False, None, float(hour), float(limit)), previous, now)


def counter_limit(tries: int | None) -> int:
    """The counters' daily limit — more than it alarms: ``COUNTER_RISES_PER_DAY``, or, with the
    boiler's tries before a lockout given, one lockout's tries less one."""
    return COUNTER_RISES_PER_DAY if tries is None else max(0, tries - 1)


def days_with_rises(counters: Sequence[Series[float]], now: float) -> int:
    """How many of the last ``COUNTER_WEEK_DAYS`` days — 24-hour stretches back from ``now`` —
    saw any counter rise; a day with no known value saw none."""
    start = now - COUNTER_WEEK_DAYS * DAY
    days = {
        int((now - t) // DAY)
        for series in counters
        for t, _rise in _rises(series, start, now) or []
    }
    return len(days)


def _counters_alarm(
    counters: Sequence[Series[float]], now: float, tries: int | None, previous: Alarm | None
) -> Alarm | None:
    """Unstable ignition from the boiler's own counts: the alarm on a day's rise, else the
    warning on the week's days; ``None`` with no counter known in the day."""
    kind = AlarmKind.UNSTABLE_IGNITION
    rises = [
        found for series in counters if (found := counter_rises(series, now - DAY, now)) is not None
    ]
    if not rises:
        return None
    limit = counter_limit(tries)
    day = _count_alarm(kind, max(rises), limit, previous, now, LAST_DAY, Level.ALARM)
    if day.active:
        return day
    days = days_with_rises(counters, now)
    if days >= COUNTER_RISE_DAYS:
        week = Alarm(
            kind, True, Level.WARNING, float(days), float(COUNTER_RISE_DAYS - 1), basis=WEEK
        )
        return settle(week, previous, now)
    return day


def unstable_ignition(
    burns: Iterable[ClassifiedBurn],
    now: float,
    shortest_s: float = DEFAULT_UNSTABLE_BURN_S,
    limit: int = UNSTABLE_BURNS_PER_CALL,
    demand: Series[bool] | None = None,
    flow: Series[float] | None = None,
    setpoint: Series[float] | None = None,
    previous: Alarm | None = None,
    known_s: float | None = None,
    counters: Sequence[Series[float]] = (),
    tries: int | None = None,
    ended_by_hold: Callable[[float, float], bool] | None = None,
) -> Alarm:
    """Complete burns shorter than ``shortest_s`` in the last day — flame lost soon after
    ignition — more than ``limit`` of them in one call for heat (``_one_call``); a hot-water burn
    (a combi's short draw at a tap) never counts (I14.14), one of unknown kind does. A burn that
    ended with the demand (a TPI zone's short on-time, followed at once) lost no flame: with
    ``demand`` — whether heat was called at each moment, VT's call where its helper's state is
    known, else the rooms (I12.7b) — only one during which, its end included, no moment is known
    without demand counts; the boiler was told to stop at such a moment. Nor did one that ended
    on the boiler's own hysteresis (P-81): with ``flow`` and ``setpoint`` mapped (given), only a
    burn that ended with the flow known and more than ``SETPOINT_REACHED_K`` below the CH
    setpoint then in force counts — either unknown at its end, it does not; with either not
    mapped every such burn counts, as before (the feature is degraded). ``known_s``: the seconds
    of the day the flame was known — under half, it cannot be judged. ``counters`` (I14.14): the
    boiler's own counts of unsuccessful starts and of flame losses, where mapped — with a known
    value in the day, their rises are judged instead of the short burns (``_counters_alarm``),
    by the boiler's ``tries`` before a lockout where given. ``ended_by_hold`` (W61,
    ``History.tells_ended``): whether the plugin's own hold ended the burn with that start and end
    — it lost no flame and never counts."""
    kind = AlarmKind.UNSTABLE_IGNITION
    by_counters = _counters_alarm(counters, now, tries, previous)
    if by_counters is not None:
        return by_counters
    if _flame_unknown(known_s, DAY):
        return settle(Alarm(kind, None, limit=float(limit), reason=UNKNOWN_INPUT), previous, now)
    counted = sorted(
        (
            b.burn
            for b in burns
            if b.burn.complete
            and not b.is_dhw  # I14.14: a combi's short draw at a tap lost no flame
            and b.burn.duration < shortest_s
            and now - DAY <= b.burn.start < now
            and _asked_throughout(demand, b.burn.start, b.burn.end)
            and _short_of_setpoint(flow, setpoint, b.burn.end)
            and not (ended_by_hold is not None and ended_by_hold(b.burn.start, b.burn.end))
        ),
        key=lambda burn: burn.start,
    )
    largest = max(
        (
            sum(1 for later in counted[index:] if _one_call(demand, first.start, later.end))
            for index, first in enumerate(counted)
        ),
        default=0,
    )
    return _count_alarm(kind, largest, limit, previous, now, CALL)


def _one_call(demand: Series[bool] | None, start: float, end: float) -> bool:
    """``[start, end]`` lies within one call for heat: no moment of it known without demand, and
    the demand known asking throughout — or, where it is not known throughout, within
    ``UNSTABLE_CLUSTER_S``."""
    if not _asked_throughout(demand, start, end):
        return False
    if demand is not None:
        asking = duration_where(demand, start, end, lambda asked: asked is True)
        if asking >= end - start - _EPSILON:
            return True
    return end - start <= UNSTABLE_CLUSTER_S


def _rises(series: Series[float], start: float, end: float) -> list[tuple[float, float]] | None:
    """Each rise of a cumulative counter over ``[start, end)`` — when, and by how much — going
    through the known values with a mark, the count reached that still stands (the first value
    at first). A step down counts nothing and leaves the mark. A step up from the mark counts
    whole. A step up from below the mark to the mark or above it is the count read back after a
    moment of 0: only what lies above the mark counts. A step up that stays below the mark means
    the boiler's count started again: it counts whole, and the count from before is forgotten.

    The last value above 0 stands beside the mark: after a fall to a lower count — a board
    changed, a false high reading gone — a gateway's 0 comes back to that count, not to the mark.

    The mark is followed from the series' first sample on, before ``start`` too: a window that
    begins while a gateway still shows its 0 would else take the count read back for a rise, a day
    after each of its resets. Only a step from a value known in the window counts in it. A series
    that itself opens with such a 0, known for less than ``OPENING_ZERO_S``, begins with the count
    it comes to. ``None`` without any known value in the window."""
    first = next((s.start for s in series.segments(start, end) if s.value is not None), None)
    if first is None:
        return None
    known = [(s.t, s.value) for s in series if s.value is not None and s.t < end]
    rises: list[tuple[float, float]] = []
    opened, mark = known[0]
    stood = mark
    for (_before_at, before), (at, after) in pairwise(known):
        if before > 0:
            stood = before
        if after <= before:
            continue
        opening = mark == 0 and known_duration(series, opened, at) < OPENING_ZERO_S
        rise = after - max(count for count in (before, mark, stood) if count <= after)
        if rise > 0 and at > first and not opening:
            rises.append((at, rise))
        mark = after
    return rises


def counter_rises(series: Series[float], start: float, end: float) -> int | None:
    """I14.14: how much a cumulative counter rose over ``[start, end)`` (``_rises``); ``None``
    without any known value in the window."""
    rises = _rises(series, start, end)
    return None if rises is None else int(sum(rise for _t, rise in rises))


def _short_of_setpoint(
    flow: Series[float] | None, setpoint: Series[float] | None, end: float
) -> bool:
    """P-81: the burn ended with the water known short of the CH setpoint then in force — its
    flame was lost — or, with flow or setpoint not mapped, it cannot be told (counted)."""
    if flow is None or setpoint is None:
        return True
    water, target = flow.value_at(end), setpoint.value_at(end)
    if water is None or target is None:
        return False  # mapped but unknown at its end: not counted
    return water < target - SETPOINT_REACHED_K - READING_TOLERANCE_K  # as read (I16.1)


def _asked_throughout(demand: Series[bool] | None, start: float, end: float) -> bool:
    """No moment of ``[start, end]`` known without demand (an unknown one may be asking)."""
    if demand is None:
        return True
    if demand.value_at(end) is False:
        return False
    return duration_where(demand, start, end, lambda asked: not asked) == 0.0


# --- early warnings ---------------------------------------------------------------------------

MIN_TREND_SAMPLES = 20


@dataclass(frozen=True, slots=True)
class Trend:
    baseline: float
    recent: float

    @property
    def change(self) -> float:
        return self.recent - self.baseline


def compare_windows(
    baseline: Sequence[float], recent: Sequence[float], min_samples: int = MIN_TREND_SAMPLES
) -> Trend | None:
    """Medians of two windows, when both have enough samples."""
    if len(baseline) < min_samples or len(recent) < min_samples:
        return None
    return Trend(statistics.median(baseline), statistics.median(recent))


def shortfall_of(
    baseline: int,
    recent: int,
    *,
    baseline_needed: int,
    recent_needed: int,
    recent_hours: float,
) -> Shortfall | None:
    """I31.10: the window a comparison lacks samples in — the baseline first, as nothing can be
    judged until it fills —, ``None`` where both have enough."""
    if baseline < baseline_needed:
        return Shortfall(BASELINE_WINDOW, baseline, baseline_needed)
    if recent < recent_needed:
        return Shortfall(RECENT_WINDOW, recent, recent_needed, recent_hours)
    return None


# I31.10: the change is compared as rounded to this many decimals, so a change of exactly the
# limit — two steps of a reading in 0.1 bar — is never past it by a floating-point remainder
# (1.4 − 1.6 is −0.2000…02, 1.5 − 1.7 is −0.1999…96).
CHANGE_DECIMALS = 6


def trend_warning(
    kind: AlarmKind,
    trend: Trend | None,
    max_change: float,
    direction: int,
    shortfall: Shortfall | None = None,
) -> Alarm:
    """Warning when the change exceeds ``max_change`` in ``direction`` (+1 up, −1 down, 0 any);
    without a trend it cannot be judged (``settle`` holds it, then shows it unknown), with what
    it lacks where the caller knows it (``shortfall``, I31.10)."""
    if trend is None:
        return Alarm(kind, None, limit=max_change, reason=UNKNOWN_INPUT, shortfall=shortfall)
    change = round(trend.change, CHANGE_DECIMALS)
    exceeded = abs(change) > max_change if direction == 0 else change * direction > max_change
    return Alarm(kind, exceeded, Level.WARNING if exceeded else None, change, max_change)


DEFAULT_PRESSURE_DROP_BAR = 0.2
# The fouling warning: flue gas minus return rising between the windows. DOE (Steam Tip Sheet #7)
# trends the flue gas "at a constant firing rate", and power alone moves flue minus return by
# 10–23 K from the lowest to the highest (Vaillant ecoTEC plus at 50/30 °C: 2–7 K at its minimum,
# 13–30 K at its maximum). So samples are compared within one band of the burner's modulation,
# ``MODULATION_BAND`` points wide — the band best covered in both windows — where a rise of more
# than ``DEFAULT_FLUE_RISE_K`` warns; with the modulation not known (not mapped, or no band with
# enough samples in both windows), every sample is compared and the step is
# ``FLUE_RISE_UNKNOWN_POWER_K``. The owner's decision of 2026-11-30; the band's width is the
# plugin's choice: within 10 points power moves the difference by at most about 2.3 K.
DEFAULT_FLUE_RISE_K = 5.0
FLUE_RISE_UNKNOWN_POWER_K = 10.0
MODULATION_BAND = 10.0
DEFAULT_HYSTERESIS_DRIFT_K = 3.0
COLD_FLOW = 35.0
STEADY_AFTER_S = 3 * MIN
# The pressure trend with the water temperature taken into account (Open after R6 #5, Y1): a
# sample every 10 min where the flame has been known off for the 10 min before; the pressure's
# rise per kelvin of water fitted over the whole history and used only where the flow spans at
# least 10 K and the fit lies within 0 to 0.05 bar/K; the pressure corrected to a 40 °C loop
# (each provisional, K4). Without a usable slope, only cold samples count, as before.
# I31.10 (a real boiler's history, 2026-12-13, `research/2026-12-13-alarm-trends-check.md`): with
# the pump running — the boiler in heating mode, its flame off — the sensor read the pump's head
# too, some 0.45 bar more: such moments made the fitted slope negative and the trend unknown for
# days, or compared the pump's moments with still ones. Where the pump or the boiler's heating mode
# is known, moments with the pump still and with it running — each so for the 10 min before — are
# never mixed: the still ones first, the running ones where those are too few (a pump that runs
# all season adds the same push to every reading, as before). And where the boiler
# burns nearly all day, few still moments come: the recent window grows from 24 h to 48 h, then
# 72 h — never into the baseline, which ends 4 days back — until it has ``MIN_RECENT_PRESSURE``
# samples; the baseline keeps ``MIN_TREND_SAMPLES``. Over 291 hours of that history the trend was
# judged in 288 instead of 158, with no warning.
PRESSURE_SAMPLE_S = 10 * MIN
QUIET_FLAME_S = 10 * MIN
SLOPE_MIN_SPAN_K = 10.0
SLOPE_MAX_BAR_PER_K = 0.05
REFERENCE_FLOW = 40.0
PRESSURE_RECENT_HOURS = (24.0, 48.0, 72.0)
MIN_RECENT_PRESSURE = 15
_EPSILON = 1e-6


@dataclass(frozen=True, slots=True)
class PressureSample:
    t: float
    pressure: float
    flow: float


def pressure_samples(
    pressure: Series[float],
    flame: Series[bool],
    flow: Series[float],
    start: float,
    end: float,
    step: float = PRESSURE_SAMPLE_S,
    pump: Series[bool] | None = None,
    pump_on: bool = False,
) -> list[PressureSample]:
    """The pressure every ``step`` in ``[start, end)`` where the flame is known off and has been
    for ``QUIET_FLAME_S`` before — no burn heating the water just then —, and pressure and flow
    are known. Where the ``pump`` is given (I31.10: the pump-running or heating-mode signal; its
    push adds to the reading), it too has been known as ``pump_on`` says for that time."""

    def held(series: Series[bool], t: float, value: bool) -> bool:
        lasted = duration_where(series, t - QUIET_FLAME_S, t, lambda state: state is value)
        return series.value_at(t) is value and lasted >= QUIET_FLAME_S - _EPSILON

    samples: list[PressureSample] = []
    t = start
    while t < end:
        p, w = pressure.value_at(t), flow.value_at(t)
        quiet = held(flame, t, False) and (pump is None or held(pump, t, pump_on))
        if p is not None and w is not None and quiet:
            samples.append(PressureSample(t, p, w))
        t += step
    return samples


def pressure_slope(samples: Sequence[PressureSample]) -> float | None:
    """The pressure's rise per kelvin of water, fitted by least squares; ``None`` where the
    flow spans less than ``SLOPE_MIN_SPAN_K`` or the fit lies outside 0 to
    ``SLOPE_MAX_BAR_PER_K`` — heating the water never lowers the pressure, and no sealed system
    swells that much."""
    if len(samples) < 2:
        return None
    flows = [s.flow for s in samples]
    if max(flows) - min(flows) < SLOPE_MIN_SPAN_K:
        return None
    mean_flow = statistics.fmean(flows)
    mean_pressure = statistics.fmean(s.pressure for s in samples)
    spread = sum((w - mean_flow) ** 2 for w in flows)
    if spread <= 0.0:
        return None
    covariance = sum((s.flow - mean_flow) * (s.pressure - mean_pressure) for s in samples)
    slope = covariance / spread
    return slope if 0.0 <= slope <= SLOPE_MAX_BAR_PER_K else None


def pressure_trend(
    pressure: Series[float],
    flame: Series[bool],
    flow: Series[float],
    baseline: tuple[float, float],
    now: float,
    pump: Series[bool] | None = None,
) -> Alarm:
    """ "Your pressure keeps falling — there is a risk of a leak": the median pressure of the
    recent window against the ``baseline`` window, falling by more than
    ``DEFAULT_PRESSURE_DROP_BAR``. The baseline needs ``MIN_TREND_SAMPLES`` samples; the recent
    window is the last 24 h, else 48 h, else 72 h, whichever first has ``MIN_RECENT_PRESSURE``
    (I31.10). With a usable slope over the whole history every quiet sample counts, corrected to
    a ``REFERENCE_FLOW`` loop — so a slow leak shows in winter too; without one only cold samples
    (flow below ``COLD_FLOW``). Where the ``pump`` is known, moments with it still and with it
    running are never compared with each other, its push adding to the reading: the still ones
    first, the running ones where the still ones are too few — a pump that runs all season.
    Too few samples: it cannot be judged, saying which window lacks how many — of the set that
    came closest."""
    lacking: list[tuple[int, Shortfall]] = []
    for running in (False, True) if pump is not None else (False,):
        samples = pressure_samples(
            pressure, flame, flow, baseline[0], now, pump=pump, pump_on=running
        )
        trend, short, count = _pressure_windows(samples, baseline, now)
        if trend is not None:
            return trend_warning(AlarmKind.PRESSURE_FALLING, trend, DEFAULT_PRESSURE_DROP_BAR, -1)
        if short is not None:
            lacking.append((count, short))
    closest = max(lacking, key=lambda found: found[0])[1] if lacking else None
    return trend_warning(
        AlarmKind.PRESSURE_FALLING, None, DEFAULT_PRESSURE_DROP_BAR, -1, shortfall=closest
    )


def _pressure_windows(
    samples: Sequence[PressureSample], baseline: tuple[float, float], now: float
) -> tuple[Trend | None, Shortfall | None, int]:
    """One set of quiet samples compared: the baseline's median against the recent window's —
    24 h, 48 h or 72 h, the first with ``MIN_RECENT_PRESSURE`` —, with the slope fitted on that
    set alone; else what it lacks. Also the samples the comparison had, to tell sets apart."""
    slope = pressure_slope(samples)

    def values(window: tuple[float, float]) -> list[float]:
        inside = [s for s in samples if window[0] <= s.t < window[1]]
        if slope is not None:
            return [s.pressure - slope * (s.flow - REFERENCE_FLOW) for s in inside]
        return [s.pressure for s in inside if s.flow < COLD_FLOW]

    before = values(baseline)
    hours, recent = PRESSURE_RECENT_HOURS[0], list[float]()
    for hours in PRESSURE_RECENT_HOURS:
        recent = values((max(now - hours * HOUR, baseline[1]), now))
        if len(recent) >= MIN_RECENT_PRESSURE:
            break
    short = shortfall_of(
        len(before),
        len(recent),
        baseline_needed=MIN_TREND_SAMPLES,
        recent_needed=MIN_RECENT_PRESSURE,
        recent_hours=hours,
    )
    trend = None if short else Trend(statistics.median(before), statistics.median(recent))
    return trend, short, len(before) + len(recent)


def _flue_points(
    flue: Series[float],
    return_temp: Series[float],
    burns: Iterable[ClassifiedBurn],
    step: float,
) -> list[tuple[float, float]]:
    """Each moment and flue gas minus return during steady heating burns (after the first
    minutes), every ``step``."""
    points: list[tuple[float, float]] = []
    for classified in burns:
        if classified.kind not in CH_KINDS:
            continue
        t = classified.burn.start + STEADY_AFTER_S
        while t < classified.burn.end:
            f, r = flue.value_at(t), return_temp.value_at(t)
            if f is not None and r is not None:
                points.append((t, f - r))
            t += step
    return points


def flue_excess_samples(
    flue: Series[float],
    return_temp: Series[float],
    burns: Iterable[ClassifiedBurn],
    step: float = MIN,
) -> list[float]:
    """Flue gas minus return during steady heating burns (after the first minutes)."""
    return [excess for _t, excess in _flue_points(flue, return_temp, burns, step)]


def modulation_band(modulation: float) -> int:
    """The band of ``MODULATION_BAND`` points a modulation falls in, 0 % to 100 % (beyond it,
    the end band)."""
    top = int(100.0 / MODULATION_BAND) - 1
    return min(top, max(0, int(modulation // MODULATION_BAND)))


def _by_band(
    flue: Series[float],
    return_temp: Series[float],
    burns: Iterable[ClassifiedBurn],
    modulation: Series[float],
) -> dict[int, list[float]]:
    """The samples of ``flue_excess_samples`` by the band of the modulation at each; a sample
    with the modulation unknown is left out."""
    bands: dict[int, list[float]] = {}
    for t, excess in _flue_points(flue, return_temp, burns, MIN):
        level = modulation.value_at(t)
        if level is not None:
            bands.setdefault(modulation_band(level), []).append(excess)
    return bands


def flue_gas_rising(
    flue: Series[float],
    return_temp: Series[float],
    baseline: Sequence[ClassifiedBurn],
    recent: Sequence[ClassifiedBurn],
    modulation: Series[float] | None = None,
) -> Alarm:
    """The fouling warning: flue gas minus return in the ``recent`` burns against the
    ``baseline`` ones, within the modulation band best covered in both windows (more than
    ``DEFAULT_FLUE_RISE_K``), else over every sample (more than ``FLUE_RISE_UNKNOWN_POWER_K``)."""
    kind = AlarmKind.FLUE_GAS_RISING
    if modulation is not None:
        before = _by_band(flue, return_temp, baseline, modulation)
        after = _by_band(flue, return_temp, recent, modulation)
        best: int | None = None
        best_count = 0
        for band in sorted(set(before) & set(after)):
            count = min(len(before[band]), len(after[band]))
            if count >= MIN_TREND_SAMPLES and count > best_count:
                best, best_count = band, count
        if best is not None:
            trend = compare_windows(before[best], after[best])
            return trend_warning(kind, trend, DEFAULT_FLUE_RISE_K, direction=1)
    trend = compare_windows(
        flue_excess_samples(flue, return_temp, baseline),
        flue_excess_samples(flue, return_temp, recent),
    )
    return trend_warning(kind, trend, FLUE_RISE_UNKNOWN_POWER_K, direction=1)


def hysteresis_samples(
    flow: Series[float],
    burns: Sequence[ClassifiedBurn],
    setpoint: Series[float] | None = None,
    max_setpoint_change: float = 1.0,
    *,
    demand: Series[bool] | None,
    ended_by_hold: Callable[[float, float], bool] | None = None,
) -> list[float]:
    """Flow when the burner stopped minus flow when it restarted, for heating cycles.

    Only pauses between two heating burns with both edges seen count, during which the demand
    (``History.zone_calling``: VT's call where its helper's state is known, else the rooms,
    I12.7b) was known "asking" throughout — a pause without demand comes from the zones, not
    the burner's hysteresis (P-29); without either, none — and,
    when the setpoint is mapped, only those during which it was known throughout and its range
    stayed within ``max_setpoint_change`` (PB-67). A pause after a burn the plugin's own hold ended
    (``ended_by_hold``, W61) is none either: the burner did not stop by itself.
    """
    samples: list[float] = []
    if demand is None:
        return samples
    for before, after in pairwise(burns):
        if before.kind not in CH_KINDS or after.kind not in CH_KINDS:
            continue
        if not (before.burn.end_seen and after.burn.start_seen):
            continue
        stop, restart = before.burn.end, after.burn.start
        asked = duration_where(demand, stop, restart, lambda calling: calling is True)
        if asked < restart - stop - _EPSILON:
            continue
        if ended_by_hold is not None and ended_by_hold(before.burn.start, stop):
            continue
        off_flow, on_flow = flow.value_at(stop), flow.value_at(restart)
        if off_flow is None or on_flow is None:
            continue
        if setpoint is not None and not _steady(setpoint, stop, restart, max_setpoint_change):
            continue
        samples.append(off_flow - on_flow)
    return samples


# I13.5: the hysteresis drift over weeks, from the days' medians — the last day against days
# 4 to 8 before trips only at about 0.55 K a day (its windows' middles 5.5 days apart): a fault,
# not a slow drift. The last week's daily medians against those of the 3 weeks ending 3 weeks
# before: middles 28 days apart, so a drift of 1 K a week shows as 4 K, past the 3 K the fast
# check uses. The limit is 3 K, or twice the base's own day-to-day scatter where it is larger
# (a robust standard deviation, 1.4826 times the median absolute deviation), so a noisy boiler
# does not cry wolf. A day's median needs 5 pauses; the last week 4 such days, the base 10
# (provisional, K4: no domestic-boiler source gives limits — general control-chart practice).
LAST_DAY = "last_day"
WEEKS = "weeks"
DAY_S = 86400.0
MIN_DAY_PAUSES = 5
SLOW_RECENT_DAYS = 7
SLOW_BASE_DAYS = (42, 21)  # the base: from 42 to 21 days before now
MIN_RECENT_MEDIANS = 4
MIN_BASE_MEDIANS = 10
SCATTER_TIMES = 2.0
MAD_TO_SD = 1.4826


def day_median(samples: Sequence[float]) -> float | None:
    """I13.5: a day's median of the hysteresis samples, kept with its day summary; ``None``
    with fewer than ``MIN_DAY_PAUSES``."""
    return statistics.median(samples) if len(samples) >= MIN_DAY_PAUSES else None


def slow_hysteresis_drift(
    medians: Iterable[tuple[float, float]],
    now: float,
    floor: float = DEFAULT_HYSTERESIS_DRIFT_K,
) -> Alarm:
    """I13.5: the hysteresis drift over weeks — the median of the last week's daily medians
    (``medians``: each day's start and median) against the median of the base's, either way,
    beyond ``floor`` or twice the base's day-to-day scatter, whichever is larger; unknown
    without enough days."""
    kind = AlarmKind.HYSTERESIS_DRIFT
    recent_from = now - SLOW_RECENT_DAYS * DAY_S
    base_from, base_to = (now - days * DAY_S for days in SLOW_BASE_DAYS)
    recent = [m for start, m in medians if recent_from <= start < now]
    base = [m for start, m in medians if base_from <= start < base_to]
    if len(recent) < MIN_RECENT_MEDIANS or len(base) < MIN_BASE_MEDIANS:
        return Alarm(kind, None, limit=floor, reason=UNKNOWN_INPUT, basis=WEEKS)
    middle = statistics.median(base)
    scatter = MAD_TO_SD * statistics.median(abs(m - middle) for m in base)
    limit = round(max(floor, SCATTER_TIMES * scatter), 1)  # shown to a tenth of a kelvin
    change = statistics.median(recent) - middle
    exceeded = abs(change) > limit
    return Alarm(kind, exceeded, Level.WARNING if exceeded else None, change, limit, basis=WEEKS)


# I31.10: the drift's samples are pauses the burner made itself while asked for heat. Where VT's
# call — or control's hold of it — ends the burns, the burner seldom stops while still asked, so
# such pauses hardly ever come and the drift would stay unknown for good (a real boiler under
# control, 2026-12-13: 1 burn in 20, never 10 pauses a day). Then the drift does not apply: off,
# with ``BURNS_FOLLOW_CALL``. A burn's end is the burner's own where the call stays on for
# ``OWN_STOP_AFTER_S`` after it (so a call ending a few seconds after the flame, its report late,
# is no own stop), the call's where it is off within that time; a burn with no call at all, or
# with the call unknown, tells nothing. It applies again once own stops pass
# ``MAX_OWN_STOP_SHARE`` of those burns; ``MIN_CALL_ENDED_BURNS`` burns ended with the call are
# needed to tell (each provisional, K4).
BURNS_FOLLOW_CALL = "burns_follow_call"
OWN_STOP_AFTER_S = 60.0
MAX_OWN_STOP_SHARE = 0.2
MIN_CALL_ENDED_BURNS = 10
MIN_HYSTERESIS_PAUSES = 10


def burns_follow_call(burns: Iterable[ClassifiedBurn], demand: Series[bool] | None) -> bool:
    """I31.10: whether the heating burns end with the call for heat — at least
    ``MIN_CALL_ENDED_BURNS`` ended with it, and the burner stopped by itself while still asked
    in no more than ``MAX_OWN_STOP_SHARE`` of the burns that had a call; ``False`` without the
    call (``demand``)."""
    if demand is None:
        return False
    own = ended = 0
    for classified in burns:
        burn = classified.burn
        if classified.kind not in CH_KINDS or not burn.end_seen:
            continue
        if duration_where(demand, burn.start, burn.end, lambda calling: calling is True) <= 0.0:
            continue  # no call during the burn: nothing it could follow
        after = (burn.end, burn.end + OWN_STOP_AFTER_S)
        if duration_where(demand, *after, lambda calling: calling is True) >= (
            OWN_STOP_AFTER_S - _EPSILON
        ):
            own += 1
        elif duration_where(demand, *after, lambda calling: calling is False) > 0.0:
            ended += 1
    return ended >= MIN_CALL_ENDED_BURNS and own <= MAX_OWN_STOP_SHARE * (own + ended)


def either_drift(fast: Alarm, slow: Alarm) -> Alarm:
    """I13.5: the hysteresis warning from both checks — on where either is (the fast one
    first: a fault), else off where either was judged, else the fast one's unknown."""
    for alarm in (fast, slow):
        if alarm.active:
            return alarm
    for alarm in (fast, slow):
        if alarm.active is False:
            return alarm
    return fast


def _steady(series: Series[float], start: float, end: float, max_range: float) -> bool:
    """Known throughout ``[start, end]`` and its range within ``max_range`` — a value that
    moves and comes back inside counts as moved (PB-67)."""
    values = [segment.value for segment in series.segments(start, end)]
    values.append(series.value_at(end))
    known = [value for value in values if value is not None]
    return len(known) == len(values) and max(known) - min(known) <= max_range


# Rooms close their valves as they warm, and a pump runs on after the burner: only a closed circuit
# that lasts is a warning (S28). Two waits, the owner's of 2027-01-01 (R14; 5 minutes before, 10
# with the flame out). While the burner burns 3 minutes: control's own hold of VT's "off" lasts 3
# at most, and a thermal actuator takes about 3 to shut.
LOW_FLOW_BURNING_S = 3 * 60.0
# With the flame out, counted from its end, or never known: the makers' commonest pump run-on. One
# that runs on longer (one boiler was seen to for 15 minutes, L3) gives the warning too.
LOW_FLOW_HOLD_S = 5 * 60.0
# The whole stretch, whatever the flame does: no burn with its run-on reaches it unwarned, and a
# flame that goes on and off cannot put the warning off for ever.
LOW_FLOW_LONGEST_S = LOW_FLOW_BURNING_S + LOW_FLOW_HOLD_S


def _low_flow_phase(
    previous: Alarm | None, since: float, flame: bool | None, now: float
) -> tuple[bool | None, float]:
    """The phase of a low-flow stretch that began at ``since``: whether it burns (``None``: not
    known) and since when. ``previous``: the alarm of the same stretch, ``None`` as it begins. A
    flame known for the first time names the phase that runs and keeps its start; one that changes
    begins a new one; one not known changes nothing."""
    if previous is None:
        return flame, since
    began = since if previous.phase_since is None else max(since, min(previous.phase_since, now))
    if flame is None or flame is previous.burning:
        return previous.burning, began
    return flame, began if previous.burning is None else now


def low_flow(
    zones: Sequence[ZoneState],
    pump_running: bool | None,
    now: float,
    max_age: float | None,
    previous: Alarm | None = None,
    dhw: bool | None = None,
    bypass: bool = False,
    has_dhw: bool = True,
    flame: bool | None = None,
    circuit_way: bool = False,
) -> Alarm:
    """Warning while the pump runs and every zone's way for the water has been closed for a
    while: no path for the water.

    The warning comes once the flame (``flame``) has burned for ``LOW_FLOW_BURNING_S`` of the
    stretch without a break, or been out, or never known, for ``LOW_FLOW_HOLD_S``
    (``_low_flow_phase``), or the stretch has lasted ``LOW_FLOW_LONGEST_S`` whatever the flame did
    (W61, R14). Once given it stays to the end of its stretch, whatever the flame does. A burn that
    long is told also where it is found over only at this step, as when control's hold ended it.

    A zone's way is ``ZoneState.water_path`` (W62): a valve's own opening or a relay's on or off,
    never VT's share (``valve_open``). Only fresh zones count. A way known to stand above
    ``ZONE_OPEN`` in any of them settles it as not low flow, also beside a zone not known (the
    value is the widest known, ``None`` where none is); so does a pump known to stand still,
    whatever cannot be read. Only with the pump running and no open way does a zone whose way
    is not known leave it not judged (``zone_without_valve``), since it could be the open path.
    ``pump_running`` comes from a pump-running or a
    CH-active signal, each by its own age limit. Not judged during hot water (the pump may serve
    it), nor on a boiler with hot water (``has_dhw``) whose hot water is unknown (P-27: storage
    charging with the valves closed); off with a bypass or a low-loss header (the water always
    has a path). Nor is it judged, with the pump running and no room's way open, while a circuit run
    by other automation asks for heat and has its own way for the water, not read shut
    (``circuit_way``, from ``core.circuit_requests.circuits_passing``). ``reason`` says why it
    cannot be judged or does not apply; what cannot be judged is held, then unknown (``settle``),
    and the wait starts again after it; an active warning is held with its first ``since``, so it
    stays on once judged again (PB-64).
    """
    kind = AlarmKind.LOW_FLOW
    if bypass:
        return Alarm(kind, False, reason="bypass", known_at=now)
    reason: str | None = None
    fresh = [z for z in zones if z.is_fresh(now, max_age)]
    if pump_running is None:
        reason = "no_pump_signal"
    elif has_dhw and dhw is None:
        reason = HOT_WATER_UNKNOWN
    elif has_dhw and dhw is True:
        reason = HOT_WATER
    elif not fresh:
        reason = "no_fresh_zone"
    known = [z.water_path for z in fresh if z.water_path is not None]
    widest = max(known, default=None)
    # W62: a way known to be open, or a pump known to stand still, settles it as not low flow,
    # whatever cannot be read; only a running pump with no open way and a zone not known leaves
    # it not judged — and a circuit that takes the water its own way, whatever the rooms read.
    if reason is None and pump_running and not (widest is not None and widest > ZONE_OPEN):
        if circuit_way:
            reason = CIRCUIT_OWN_WAY
        elif len(known) < len(fresh):
            reason = "zone_without_valve"
    if reason is not None:
        held = settle(Alarm(kind, None, reason=reason), previous, now)
        if held.reason == HELD and held.active is True and previous is not None:
            held = replace(held, since=previous.since)
        return held
    if not pump_running or widest is None or widest > ZONE_OPEN:
        return Alarm(kind, False, None, widest, ZONE_OPEN, known_at=now)
    since = now
    given = False
    same: Alarm | None = None  # the alarm so far, where its stretch goes on
    if previous is not None and previous.since is not None and previous.since <= now:
        since = previous.since
        given = previous.active is True
        same = previous
    burned, burned_since = _low_flow_phase(same, since, None, now)  # the phase up to this step
    burning, phase_since = _low_flow_phase(same, since, flame, now)
    wait = LOW_FLOW_BURNING_S if burning else LOW_FLOW_HOLD_S
    active = (
        given
        or (burned is True and now - burned_since >= LOW_FLOW_BURNING_S)
        or now - phase_since >= wait
        or now - since >= LOW_FLOW_LONGEST_S
    )
    level = Level.WARNING if active else None
    return Alarm(
        kind,
        active,
        level,
        widest,
        ZONE_OPEN,
        since=since,
        known_at=now,
        burning=burning,
        phase_since=phase_since,
    )


# --- decision 10: a circuit's water too hot for its maximum -------------------------------------

# The circuit's maximum limits the setpoint; the boiler may overshoot it by its own hysteresis.
# Once the measured flow has stayed above the user's alarm temperature for the user's time, an
# information alarm; it clears below the alarm temperature by this much (provisional, K4).
CIRCUIT_ALARM_HYSTERESIS_K = 1.0
CIRCUIT_ALARM_RISE_K = 5.0  # the alarm temperature's starting value: the maximum + 5 K (decided)
CIRCUIT_ALARM_MIN = 10.0  # the time's starting value, in minutes (decided)
NO_FLOW_READING = "no_flow_reading"
CIRCUIT_NOT_MEASURED = "circuit_not_measured"


def circuit_flow(
    circuit: Circuit,
    boiler_flow: float | None,
    own_flow: float | None,
    *,
    own_mapped: bool = False,
    hot_water: bool | None = False,
) -> tuple[float | None, str | None]:
    """The flow a circuit's emitters get, as the too-hot alarm judges it, or why it is not
    known: the circuit's own flow sensor where it reads, else the boiler's flow for an unmixed
    circuit; a passive fixed or mixed circuit without its own reading is not measured —
    ``own_mapped``: it has a sensor that does not read now. Readings are fresh or ``None``.
    ``hot_water``: hot water takes the boiler's heat now (it has priority) — the unmixed
    circuit gets none of it, so the boiler's flow does not show it (the user's decision,
    2026-10-12); not known (``None``), it is judged as before, so a real overheat is not
    missed."""
    if own_flow is not None:
        return own_flow, None
    if circuit.unmixed:
        if boiler_flow is None:
            return None, NO_FLOW_READING
        return (None, HOT_WATER) if hot_water is True else (boiler_flow, None)
    return None, NO_FLOW_READING if own_mapped else CIRCUIT_NOT_MEASURED


def circuit_too_hot(
    flow: float | None,
    alarm_at: float,
    hold_s: float,
    now: float,
    previous: Alarm | None,
    reason: str | None = None,
) -> Alarm:
    """The circuit's water too hot (decision 10), information only: active once ``flow`` has
    stayed above ``alarm_at`` for ``hold_s``; it clears only below ``alarm_at`` by
    ``CIRCUIT_ALARM_HYSTERESIS_K``. Without a flow reading (``no_flow_reading``), or while hot
    water takes the boiler's heat from a circuit the boiler's flow measures (``hot_water``), it
    cannot be judged: held, then unknown (S-16, Y1), its wait begun again after; a circuit no
    reading can ever show (``circuit_not_measured``) is inactive with that reason — the alarm
    does not apply. A wait begun later than now — the clock set back — begins now."""
    kind = AlarmKind.CIRCUIT_TOO_HOT
    if flow is None:
        why = reason or NO_FLOW_READING
        if why == CIRCUIT_NOT_MEASURED:
            return Alarm(kind, False, limit=alarm_at, reason=why, known_at=now)
        return settle(Alarm(kind, None, limit=alarm_at, reason=why), previous, now)
    prior = previous if previous is not None and previous.active is not None else None
    if prior is not None and prior.active and flow >= alarm_at - CIRCUIT_ALARM_HYSTERESIS_K:
        return Alarm(kind, True, Level.WARNING, flow, alarm_at, since=prior.since, known_at=now)
    if flow <= alarm_at:
        return Alarm(kind, False, None, flow, alarm_at, known_at=now)
    since = now
    if prior is not None and not prior.active and prior.since is not None:
        since = min(prior.since, now)
    active = now - since >= hold_s
    level = Level.WARNING if active else None
    return Alarm(kind, active, level, flow, alarm_at, since=since, known_at=now)


# --- W21: VT gets nothing new from its outdoor sensor ------------------------------------------


def outdoor_silent(silence: OutdoorSilence | None, now: float, previous: Alarm | None) -> Alarm:
    """W21: a warning while at least one room counts — VT has cut its heat for the outdoor
    sensor's silence, or is about to (``core.vt_safety``). Information only. Where no room's
    outdoor clock can be read (``NO_ZONE_DATA``), or the look itself failed (``silence`` is
    ``None``, ``UNKNOWN_INPUT``), it cannot be judged: held, then unknown (S-16), never "OK".
    ``since`` is the oldest outdoor clock among the rooms that count."""
    kind = AlarmKind.OUTDOOR_SILENT
    if silence is None:
        return settle(Alarm(kind, None, reason=UNKNOWN_INPUT), previous, now)
    if not silence.judged:
        return settle(Alarm(kind, None, reason=NO_ZONE_DATA), previous, now)
    if not silence.rooms:
        return Alarm(kind, False, known_at=now)
    return Alarm(kind, True, Level.WARNING, since=silence.since, known_at=now)


# --- notifications (Y1) ------------------------------------------------------------------------

# A notification closes after this long of known readings in the normal range (decision 7:
# "about an hour"; provisional, K4).
NOTICE_CLOSE_S = HOUR


@dataclass(frozen=True, slots=True)
class Notice:
    """A notification — a repair issue telling the user what to do: whether it is open, and
    since when the readings have been known and in the normal range."""

    open: bool = False
    normal_since: float | None = None


def follow_notice(notice: Notice, raised: bool, normal: bool | None, now: float) -> Notice:
    """Open while ``raised`` — its alarm level held, or its trend exceeded. Once open, it closes
    after ``NOTICE_CLOSE_S`` of known readings in the normal range (``normal``): a reading
    outside it, or an unknown one (``None``), keeps it open and starts that hour again. A moment
    later than now (the clock set back) starts it again now."""
    if raised:
        return Notice(True)
    if not notice.open:
        return Notice()
    if normal is not True:
        return Notice(True)
    since = notice.normal_since
    since = now if since is None or since > now else since
    if now - since >= NOTICE_CLOSE_S:
        return Notice()
    return Notice(True, since)


# --- boiler protection: the boiler's own fault (Y1) -------------------------------------------

# A fault the boiler reports stops heating once it has read a known "on" this long (decision 7's
# hold; provisional, K4); it ends in the step every mapped fault reads off, unknown or
# unavailable (SB-31).
BOILER_FAULT_HOLD_S = ALARM_HOLD_S


def fault_counts(flag: bool | None, *, gated: bool, gate: bool | None) -> bool:
    """A fault signal counts while it reads a known "on" — an unknown or unavailable one counts
    as no fault. ``gated``: it comes from the OpenTherm Gateway, which reads the fault details
    once per new fault and never again after it clears (Q3.9), so it counts only while the
    boiler's general fault indication (``gate``) reads a known "on" too (provisional, K4)."""
    return flag is True and (not gated or gate is True)


def follow_fault(since: float | None, on: bool, now: float) -> float | None:
    """Since when a fault has counted without a break; ``None`` once it does not. A moment
    later than now (the clock set back) starts it again now."""
    if not on:
        return None
    return now if since is None or since > now else since


def fault_holds(since: float | None, now: float) -> bool:
    """The fault has counted for ``BOILER_FAULT_HOLD_S``: control sends its usual "off"."""
    return since is not None and now - since >= BOILER_FAULT_HOLD_S


def fault_stops(stopped: bool, since: Iterable[float | None], now: float) -> bool:
    """The fault stop after this step: it begins once a mapped fault has counted for
    ``BOILER_FAULT_HOLD_S``, and holds while any mapped fault still counts — one that began
    during the stop included, however short (SB-31) — ending in the step none does."""
    sinces = list(since)
    if any(fault_holds(s, now) for s in sinces):
        return True
    return stopped and any(s is not None for s in sinces)
