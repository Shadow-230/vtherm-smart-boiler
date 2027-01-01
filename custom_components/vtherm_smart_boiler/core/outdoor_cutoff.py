"""The outdoor cut-off: central heating held off above an outdoor temperature (W33).

Above a threshold — 20 °C unless the user sets another — control holds central heating off
whatever VT calls, on the outdoor value the heating curve uses (``core.curve.OutdoorState``: its
effective value, the lower of the current reading and its mean, and its source). Hot water is not
touched; control applies it (``core.controller``). This module only works out the cut-off's state,
at every control step, control on or off (``follow_cutoff``; the owner's decisions of 2026-12-16
and 2026-12-18, ``docs/en/development/plans/plan-w33-outdoor-cutoff.md`` R2):

1. The option off (``CutoffConfig.on`` false, or none given) never holds (``off``); one that
   cannot be used (``cutoff_problem``) never holds either (``invalid``).
2. A live reading — the curve's source ``sensor`` or ``weather`` — or the curve's last value
   held for its hour after the readings are lost (``held``) is compared by the band (rule 5): a
   dropout under the hour changes nothing. While a sensor kept as reading too warm reads colder
   than the held value, its reading is the value compared (W40, ``core.curve.update_outdoor``):
   being the lower one, it can end the holding, never start it.
3. The outdoor sensor without a reading and the weather entity standing in: for the curve's hour
   (``ControlConfig.outdoor_hold_s``, by default ``core.curve.DEFAULT_HOLD_S``) after the
   cut-off last acted on the sensor, the state stays as it was, as on ``held``; then the weather
   entity is compared. Not while control keeps the sensor left out (stuck, or reading too warm:
   ``core.signal_check.OutdoorRejection``), with or without a reading of its own: the weather
   entity is compared at once. So a sensor that drops out and comes back changes the state at most
   once an hour.
4. A frozen reading: where the live source — the sensor or the weather entity — has sent no report
   for ``FROZEN_S``, the cut-off lets go (``no_live_reading``). A source that reports only on a
   change earns no age limit (``core.freshness``), so its last value would otherwise stay "fresh"
   for ever. A report "later than now" (the wall clock set back) counts from the step that found
   it.
5. The band: holding starts once the value is above the threshold (strictly), and ends once it is
   at or below the threshold less the band; in between the state stays as it was.
6. No live reading past the hour — the curve's day mean (``average_24h``), its cold-day value
   (``cold_day``), or no finite value at all: not holding, at once (``no_live_reading``); heating
   follows VT. **The day's mean is never compared:** every maker that says what it does on an
   outdoor-sensor fault heats — Danfoss assumes 0 °C, Viessmann controls as at 0 °C, Buderus
   Logamatic 4000 the design minimum, Honeywell undoes its cut-off — and none keeps its cut-off
   (research/2026-12-18-w33-literature-manufacturers.md §15.8; the owner's decision 13).
7. A live reading back after rule 4 or 6 is compared from "not holding", with no re-arm delay.
8. Nothing of the cut-off's own state is stored: after a restart it starts "not holding", and the
   time it last acted on the sensor is unknown (rule 3 then compares the weather entity at once).
   Whether the sensor is left out, which the cut-off is given, control stores (W40).

Pure: no Home Assistant import.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

from .curve import DEFAULT_HOLD_S, OutdoorSource, OutdoorState

HOUR = 3600.0
# The threshold, °C. Its range is the makers' commonest, 10–30 °C (Remeha AP073, Buderus
# Logamatic 4000); its default sits among the makers' (17–25 °C, most often 17–20 °C): 20 °C with
# Danfoss, Honeywell, Brötje and Wolf, and at the bottom of the US warm weather shutoff's factory
# 68–72 °F (Arena 2013, PDF pp. 22, 36). The owner chose 10 °C over 15 °C for the bottom
# (W33-D2).
THRESHOLD_MIN_C = 10.0
THRESHOLD_MAX_C = 30.0
THRESHOLD_DEFAULT_C = 20.0
# The band (hysteresis), K. Its default is the makers' value: on again 1 K below (Honeywell,
# Siemens LMS14, Buderus/Bosch), or ±1 K (Siemens RVA63, RVS46). Its range is the plugin's own,
# provisional (K4): no maker, standard or study gives one; below 0.5 K a sensor reporting in half
# degrees would toggle it on one step (``core.signals``), and 3 K is the plugin's choice.
BAND_MIN_K = 0.5
BAND_MAX_K = 3.0
BAND_DEFAULT_K = 1.0
# The form's step for both, 0.5; a stored value off the step (as a °F answer gives) stays usable:
# only the bounds and the floor count (R1).
STEP = 0.5
# The point where heating returns, threshold − band, never below this: the range's bottom less the
# default band, so 10 °C keeps working with 1 K. The plugin's own, provisional (K4): no source
# gives such a floor.
RETURN_FLOOR_C = 9.0
# The floor compared with a tolerance, the same in the form and in the stored value's parser: two
# values stored rounded to two decimals, each off by up to 0.005 (a °F answer; R1).
FLOOR_TOLERANCE_K = 0.01
# Rule 4 (W33-D17): a live source that has sent no report for this long is let go. The plugin's
# own, provisional (K4): no source gives one.
FROZEN_S = 6 * HOUR
# Rule 3 (W33-D16): the weather entity standing in for a sensor without a reading keeps the state
# this long after the cut-off last acted on the sensor — the curve's own hour: the controller
# passes its ``ControlConfig.outdoor_hold_s`` (``follow_cutoff``'s ``hold_s``); this is the
# default for a caller that gives none.
STAND_IN_HOLD_S = DEFAULT_HOLD_S
# Rules 2 and 6: the curve's sources the cut-off compares, in one place — the live ones and the
# curve's hour. Every other source (the day's mean, the cold-day value) is no live reading.
COMPARED_SOURCES = frozenset({OutdoorSource.SENSOR, OutdoorSource.WEATHER, OutdoorSource.HELD})
LIVE_SOURCES = frozenset({OutdoorSource.SENSOR, OutdoorSource.WEATHER})
# Equal is equal: a value and a bound worked out in floating point (20.56 − 0.56) are compared
# with this slack, so "at or below threshold − band" holds at the bound itself.
_EPSILON = 1e-9


class CutoffStatus(StrEnum):
    OFF = "off"  # the option off
    HOLDING = "holding"  # central heating held off
    BELOW = "below"  # no hold: under the threshold, or in the band coming from below
    NO_LIVE_READING = "no_live_reading"  # no live reading past the hour, or a frozen source
    INVALID = "invalid"  # the stored option cannot be used: off, a repair issue names it


class CutoffProblem(StrEnum):
    """Why a stored option cannot be used (W33-D13)."""

    THRESHOLD = "threshold"  # missing, not a finite number, or outside 10–30 °C
    BAND = "band"  # missing, not a finite number, or outside 0.5–3 K
    FLOOR = "floor"  # threshold − band below ``RETURN_FLOOR_C``


@dataclass(frozen=True, slots=True)
class CutoffConfig:
    """The option as control reads it: ``on``; the threshold (°C) and the band (K) — ``None``
    where the option is off or a stored value cannot be used. Never raises: a value that cannot be
    used is kept as it is, and ``cutoff_problem`` names it (W33-D13). In ``core`` the option is
    off unless given (``ControlConfig.outdoor_cutoff``); "on at 20 °C with 1 K" is the settings'
    default only."""

    on: bool = True
    threshold: float | None = THRESHOLD_DEFAULT_C
    band: float | None = BAND_DEFAULT_K


@dataclass(frozen=True, slots=True)
class CutoffState:
    """The cut-off after a step: whether it holds, its status and since when (never later than
    the step), when it last acted on the outdoor sensor (rule 3; in memory only, never stored),
    and what the status shows — the value read and its source, when that source last reported
    (``None``: not known), and the threshold and band acted on (``None`` while off or unusable).
    ``reported_raw``: the report time as given, to tell a report "later than now" seen again
    (rule 4)."""

    holding: bool = False
    status: CutoffStatus = CutoffStatus.OFF
    since: float | None = None
    sensor_at: float | None = None
    value: float | None = None
    source: OutdoorSource | None = None
    reported_at: float | None = None
    threshold: float | None = None
    band: float | None = None
    reported_raw: float | None = None


def _finite(value: object) -> float | None:
    """``value`` as a finite number; ``None`` for anything else (a flag, NaN, ±inf, text)."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    try:
        number = float(value)
    except OverflowError:  # an integer too large for a float
        return None
    return number if math.isfinite(number) else None


def cutoff_problem(threshold: object, band: object) -> CutoffProblem | None:
    """What makes a threshold and a band unusable, the threshold first; ``None`` where both can be
    used. Only the bounds and the floor count, never the step; the floor with
    ``FLOOR_TOLERANCE_K``. The form and the stored value's parser share it (R1)."""
    t, b = _finite(threshold), _finite(band)
    if t is None or not THRESHOLD_MIN_C <= t <= THRESHOLD_MAX_C:
        return CutoffProblem.THRESHOLD
    if b is None or not BAND_MIN_K <= b <= BAND_MAX_K:
        return CutoffProblem.BAND
    if t - b < RETURN_FLOOR_C - FLOOR_TOLERANCE_K:
        return CutoffProblem.FLOOR
    return None


def _since(previous: CutoffState, status: CutoffStatus, now: float) -> float:
    """Since when ``status`` holds: from now where it changed; a start later than now — the wall
    clock set back — counts from now."""
    if status is not previous.status or previous.since is None or previous.since > now:
        return now
    return previous.since


def _report_time(previous: CutoffState, raw: float | None, now: float) -> float | None:
    """When the live source last reported, as rule 4 counts it: ``None`` where not known (no
    finite moment); one later than now — the wall clock set back — counts from the first step
    that found it, for as long as the source gives that same report, so the release comes
    ``FROZEN_S`` from that step, never earlier."""
    if raw is None:
        return None
    counted = min(raw, now)
    kept = previous.reported_at
    if previous.reported_raw == raw and kept is not None and kept <= counted:
        return kept
    return counted


def follow_cutoff(
    previous: CutoffState,
    config: CutoffConfig | None,
    outdoor: OutdoorState,
    sensor_rejected: bool,
    reported_at: float | None,
    now: float,
    *,
    hold_s: float = STAND_IN_HOLD_S,
) -> CutoffState:
    """The cut-off after this step (the module's rules): from the ``previous`` state, the option
    (``config``; ``None``: off), the outdoor state the curve uses after this step (``outdoor``),
    whether the outdoor sensor is left out (``sensor_rejected``: control keeps it so, stuck or
    reading too warm), when the live source the curve took last reported (``reported_at``,
    ``None``: not known — rule 4 does not act) and the curve's hour (``hold_s``, rule 3: the one
    the curve holds its last value for)."""
    value, source = _finite(outdoor.effective), outdoor.source
    if config is None or not config.on:
        return CutoffState(
            status=CutoffStatus.OFF,
            since=_since(previous, CutoffStatus.OFF, now),
            value=value,
            source=source,
        )
    threshold, band = _finite(config.threshold), _finite(config.band)
    if cutoff_problem(threshold, band) is not None or threshold is None or band is None:
        return CutoffState(
            status=CutoffStatus.INVALID,
            since=_since(previous, CutoffStatus.INVALID, now),
            value=value,
            source=source,
        )
    raw = _finite(reported_at) if source in LIVE_SOURCES else None
    report = _report_time(previous, raw, now)
    sensor_at = None if previous.sensor_at is None else min(previous.sensor_at, now)
    if sensor_rejected:
        sensor_at = None  # rule 3 is for a sensor without a reading, not one left out

    def state(holding: bool, status: CutoffStatus, acted_at: float | None) -> CutoffState:
        return CutoffState(
            holding=holding,
            status=status,
            since=_since(previous, status, now),
            sensor_at=acted_at,
            value=value,
            source=source,
            reported_at=report,
            threshold=threshold,
            band=band,
            reported_raw=raw,
        )

    if value is None or source not in COMPARED_SOURCES:
        return state(False, CutoffStatus.NO_LIVE_READING, sensor_at)  # rule 6
    if report is not None and now - report > FROZEN_S:
        return state(False, CutoffStatus.NO_LIVE_READING, sensor_at)  # rule 4
    if (
        source is OutdoorSource.WEATHER
        and sensor_at is not None
        and now - sensor_at <= hold_s
        and previous.status in (CutoffStatus.HOLDING, CutoffStatus.BELOW)
    ):
        # Rule 3: the weather entity standing in for a sensor without a reading — shown, not
        # compared, for the hour after the cut-off last acted on the sensor (inclusive, as the
        # curve's own hour, ``core.curve.update_outdoor``).
        return state(previous.holding, previous.status, sensor_at)
    if source is OutdoorSource.SENSOR:
        sensor_at = now
    if previous.holding:
        holding = value > threshold - band + _EPSILON  # rule 5: ends at or below threshold − band
    else:
        holding = value > threshold + _EPSILON  # rule 5: starts strictly above the threshold
    return state(holding, CutoffStatus.HOLDING if holding else CutoffStatus.BELOW, sensor_at)
