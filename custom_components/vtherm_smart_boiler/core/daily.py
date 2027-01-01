"""Daily summaries: what the boiler diagnosis needs from each local day, kept for up to a year.

A day's summary holds only amounts that add up across days — known time, heating starts and
burns, the hours with heating, the condensing share as its parts, degree-days, heating gas and
the gas other consumers used, the time under control, the seconds per whole °C of outdoor
temperature and the heating starts hour by hour — so the diagnosis over any window is built from
its days, and the Boiler page draws the starts by hour (I10.7). The load share is not
kept: it is computed from the days' outdoor temperatures with the building model of now (P-91),
so stored days never mix load models. The raw history is kept for a few days only; the
summaries outlive it (``docs/en/specification/scope.md`` §10).

A burn across midnight is found whole, twelve hours on each side of the day: it is one burn of
the day it started in, its time split at midnight, and a day waits for such a burn to end
before it is summarised (P-83). A day checks the boiler's outdoor sensor against the weather
over that day and leaves a stuck one out (P-86). I13.5 adds three figures each day keeps: its
burns under 3 minutes, the gas counted as hot water (the hot-water self-check) and the median of
its hysteresis samples (the drift over weeks). The evidence of 2026-11-30 adds two: the
heating burn time at full rate (the fuel each start costs) and the return's time integral over
the condensing share's basis (the mean return); and its heating per 5 K outdoor band, so the
diagnosis can weigh each band to a reference season (``core.season``). I16.4 adds its heating
starts split by their trigger (``core.starts``), shown beside the diagnosis's starts. W53 adds
the heating burns by band of their water temperature — long, short and undecided
(``core.water_bands``, W54) —, the evidence of the minimum flow temperature for mild weather. I18.1:
the Boiler page's own windows find their burns the same way (``summarize_window``). W63 adds two
more: the hours of the day in which the flame was not known for most of the hour
(``unseen_hours``), so the page tells an hour with no starts from an hour with no data, and the
key of the gas source the day was measured with (``DaySummary.gas_key``), so the energy signature
never draws two sources in one line. W61 adds whether the plugin kept wanted heat back for long that
day (``held_long``): the building's fit leaves such a day out; and a burn its hold ended gives no
hysteresis sample.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import asdict, astuple, dataclass, fields, replace
from itertools import chain
from typing import Any

from .alarms import day_median, hysteresis_samples
from .breaks import BreakBands
from .building import (
    HELD_LONG_S,
    DayPoint,
    EarlyValue,
    LoadFit,
    early_building,
    fit_daily_load,
)
from .controller import ControlMode
from .cycles import ClassifiedBurn, find_burns
from .diagnosis import (
    DiagnosisOptions,
    DiagnosisResult,
    LoadBasis,
    assess,
)
from .history import History
from .metrics import (
    CH_KINDS,
    DEFAULT_CONDENSING_RETURN,
    CycleStats,
    Share,
    cycle_stats,
    return_stats,
)
from .monitor import MonitorOptions, MonitorSummary, full_rate_s, summarize
from .parameters import Estimate, ParameterKey, ParameterSet
from .season import BandFigures, band_of, banded_load_share, reference_weights, weigh
from .series import Series, duration_where, known_duration, time_weighted_mean
from .signal_check import OutdoorStatus, check_outdoor
from .signals import Signal
from .starts import StartSplit, classify_starts, split_starts
from .water_bands import SEARCH_MARGIN_S, WaterBands, count_water_bands
from .water_source import ONE_WATER, HouseWaters

HOUR = 3600.0
DAY = 86400.0
KEEP_DAYS = 365
# I14.19: a day summarised under other settings is summarised again only this far back — the
# diagnosis's reach (four weeks: research/2026-11-29-i14-curves-and-thresholds.md); an older day
# keeps its summary, so a settings change does not read the recorder a year back.
RESUMMARISE_DAYS = 28
FIT_COVERAGE = 0.9  # a day the fit uses is known for this much of it
# P-83: burns are found this far on each side of a day, so one across midnight is whole; and a
# day is summarised once no burn that started in it still runs, or this long after its end
# (provisional, K4).
DAY_MARGIN_S = SEARCH_MARGIN_S  # 12 hours; defined in ``water_bands``, which this imports
DAY_SETTLE_S = 6 * HOUR
# P-96 (A12): the control states in which the plugin controls the boiler, and the time under
# control from which a day counts as under control — in the diagnosis's count (I15.3) and the
# signature's own days (provisional, K4). "frost": the plugin's own
# frost heating, gone with I12.10 (decision 4), as the control-state history from before keeps it.
CONTROLLED_MODES = frozenset(
    {
        *(
            mode.value
            for mode in (
                ControlMode.HEATING,
                ControlMode.IDLE,
                ControlMode.FALLBACK,
                ControlMode.BOILER_FAULT,
            )
        ),
        "frost",
    }
)
CONTROLLED_DAY_S = HOUR
# P-91: a day's outdoor temperatures are kept in whole °C within these ends, colder or warmer
# ones counted at the end (provisional, K4).
OUTDOOR_LOW = -30
OUTDOOR_HIGH = 30
# W63: an hour counts as seen where the flame was known for this much of it (the day's own
# coverage, ``FIT_COVERAGE``); and the last hour a day can have, 0 to 25 — a day is 23 to 26 hours
# at most (``DAY_LENGTH_TOLERANCE_S``), and the page reads no more than 26 entries of
# ``hourly_starts``.
HOUR_COVERAGE = 0.9
MAX_UNSEEN_HOUR = 25

type OutdoorSeconds = tuple[tuple[int, float], ...]


@dataclass(frozen=True, slots=True)
class DaySummary:
    start: float
    end: float
    observed_s: float  # flame state known
    starts: int  # heating burns whose start was seen
    complete_burns: int
    short_burns: int
    burn_s: float
    heating_s: float  # time in the clock hours with heating
    condensing_s: float  # heating burn time with a condensing return
    condensing_basis_s: float  # heating burn time with the return known
    degree_days: float | None
    gas: float | None  # heating gas, hot water and other consumers left out where known
    outdoor_mean: float | None = None  # over the day, when known for most of it
    heat_kwh: float | None = None  # heating output, when known for every burn
    settings: str = ""  # the key of the settings it was summarised with ("": not known)
    # S-31: gas the meter counted with the burner known off (another consumer), shown apart;
    # ``None`` without a meter.
    other_gas: float | None = None
    # P-96: time with the plugin controlling the boiler; ``None``: stored before it was kept —
    # uncontrolled, as no release controlled before.
    controlled_s: float | None = None
    # P-91: seconds per whole °C of outdoor temperature (``OUTDOOR_LOW`` to ``OUTDOOR_HIGH``),
    # the temperatures known that day in order; ``None``: stored before it was kept — left out
    # of the load criterion.
    outdoor_s: OutdoorSeconds | None = None
    # I10.7: the heating starts in each hour from the day's start — as many as the day has hours,
    # 23 or 25 at a clock change — adding up to ``starts``; ``None``: stored before they were kept.
    hourly_starts: tuple[int, ...] | None = None
    # I13.5: the complete heating burns under 3 minutes (of ``complete_burns``); the gas of the
    # burns known as hot water, where the heating gas is known whole; the median of the day's
    # hysteresis samples, with 5 of them or more. ``None``: not known, or stored before.
    very_short_burns: int | None = None
    dhw_gas: float | None = None
    hysteresis_median: float | None = None
    # The heating burn time at the boiler's full rate (``CycleStats.full_rate_s``) and the
    # return's time integral over ``condensing_basis_s`` (°C·s). ``None``: not known, or stored
    # before they were kept.
    full_rate_s: float | None = None
    return_degree_s: float | None = None
    # The heating per outdoor band, by each burn's outdoor temperature at its start; ``None``:
    # that temperature not known for every heating burn, or stored before bands were kept.
    bands: tuple[tuple[int, BandFigures], ...] | None = None
    # I16.4: the day's heating starts by their trigger; ``None``: stored before it was kept.
    start_split: StartSplit | None = None
    # W33-D14: the outdoor cut-off held heating off at some moment of the day while VT called
    # (``History.cutoff_held_while_called``), found as the day is summarised and kept with it, as
    # the raw history is gone long before the summary: the heating threshold's fit leaves the day
    # out whole (``DayPoint.cutoff_held``). ``False`` where stored before it was kept: no release
    # before had the cut-off.
    cutoff_held: bool = False
    # W53: the heating burns counted by band of the water temperature they were set to, the main
    # curve's and those of the hours a device held the boiler (``core.water_bands``); ``None``:
    # not known — stored before they were kept or under another counting rule (W54: counted
    # again from the history while it holds the day), a setpoint or the flame or flow not mapped,
    # or the bands stored could not be true (the day is kept all the same: the heat loss rests
    # on it).
    water_bands: WaterBands | None = None
    # W63: the hours from the day's start — as many as ``hourly_starts`` has — in which the flame
    # was known for less than ``HOUR_COVERAGE`` of the hour, so an hour without starts and an
    # hour without data are told apart; ``None``: stored before it was kept, and never filled in
    # later. A stored value that cannot be read as such a list reads as ``None`` and never drops
    # the day.
    unseen_hours: tuple[int, ...] | None = None
    # W63: the key of the gas source the day's gas was measured with (``coordinator.gas_key``),
    # ``""`` where not known. Apart from ``settings``, which also covers entities that have
    # nothing to do with the gas. A stored value that is no text reads as ``""``.
    gas_key: str = ""
    # W61: wanted heat was held back for over ``HELD_LONG_S`` in all that day
    # (``History.held_wanted_s``), the cut-off's own time left out: the building's fit leaves the
    # day out (``DayPoint.held_long``). ``False`` where stored before it was kept.
    held_long: bool = False

    @classmethod
    def empty(cls, start: float, end: float) -> DaySummary:
        return cls(start, end, 0.0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, None, None)

    @property
    def fit_point(self) -> DayPoint | None:
        """The day as the building fit uses it: known outdoor, complete heat, most of it seen."""
        if (
            self.outdoor_mean is None
            or self.heat_kwh is None
            or self.observed_s < FIT_COVERAGE * (self.end - self.start)
        ):
            return None
        # A day of 23 or 25 hours (the clock change) counts as a whole day of heating.
        return DayPoint(
            self.outdoor_mean,
            self.heat_kwh * DAY / (self.end - self.start),
            self.start,
            cutoff_held=self.cutoff_held,
            held_long=self.held_long,
        )

    @property
    def has_data(self) -> bool:
        return self.observed_s > 0

    @property
    def under_control(self) -> bool:
        """P-96: controlled for ``CONTROLLED_DAY_S`` or more — counted by the diagnosis, which
        covers it all the same (I15.3)."""
        return self.controlled_s is not None and self.controlled_s >= CONTROLLED_DAY_S

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        if self.outdoor_s is not None:
            data["outdoor_s"] = [[temperature, seconds] for temperature, seconds in self.outdoor_s]
        if self.hourly_starts is not None:
            data["hourly_starts"] = list(self.hourly_starts)
        if self.bands is not None:
            data["bands"] = [[band, figures.to_dict()] for band, figures in self.bands]
        data["water_bands"] = None if self.water_bands is None else self.water_bands.to_stored()
        if self.unseen_hours is not None:
            data["unseen_hours"] = list(self.unseen_hours)
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DaySummary:
        """A stored summary; raises ``KeyError``, ``TypeError`` or ``ValueError`` when broken."""

        def number(key: str) -> float:
            return float(data[key])

        def optional(key: str) -> float | None:
            return None if data.get(key) is None else float(data[key])

        def outdoor() -> OutdoorSeconds | None:
            raw = data.get("outdoor_s")
            if raw is None:
                return None
            return tuple((int(temperature), float(seconds)) for temperature, seconds in raw)

        def hourly() -> tuple[int, ...] | None:
            raw = data.get("hourly_starts")
            return None if raw is None else tuple(int(count) for count in raw)

        def count(key: str) -> int | None:
            return None if data.get(key) is None else int(data[key])

        def bands() -> tuple[tuple[int, BandFigures], ...] | None:
            raw = data.get("bands")
            if raw is None:
                return None
            return tuple((int(band), BandFigures.from_dict(figures)) for band, figures in raw)

        def water() -> WaterBands | None:
            # Bands that cannot be true read as none: the day itself stays (W53).
            raw = data.get("water_bands")
            return None if raw is None else WaterBands.from_stored(raw)

        def split() -> StartSplit | None:
            raw = data.get("start_split")
            return None if raw is None else StartSplit.from_dict(raw)

        def unseen() -> tuple[int, ...] | None:
            # W63: a list of different whole numbers (no booleans) of 0 to ``MAX_UNSEEN_HOUR``;
            # anything else reads as not kept, the day itself stays.
            raw = data.get("unseen_hours")
            if not isinstance(raw, list):
                return None
            hours = [
                hour
                for hour in raw
                if isinstance(hour, int)
                and not isinstance(hour, bool)
                and 0 <= hour <= MAX_UNSEEN_HOUR
            ]
            if len(hours) != len(raw) or len(set(hours)) != len(hours):
                return None
            return tuple(sorted(hours))

        def gas_source_key() -> str:
            raw = data.get("gas_key")
            return raw if isinstance(raw, str) else ""

        try:
            return cls(
                start=number("start"),
                end=number("end"),
                observed_s=number("observed_s"),
                starts=int(data["starts"]),
                complete_burns=int(data["complete_burns"]),
                short_burns=int(data["short_burns"]),
                burn_s=number("burn_s"),
                heating_s=number("heating_s"),
                condensing_s=number("condensing_s"),
                condensing_basis_s=number("condensing_basis_s"),
                degree_days=optional("degree_days"),
                gas=optional("gas"),
                outdoor_mean=optional("outdoor_mean"),
                heat_kwh=optional("heat_kwh"),
                settings=str(data.get("settings") or ""),
                other_gas=optional("other_gas"),
                controlled_s=optional("controlled_s"),
                outdoor_s=outdoor(),
                hourly_starts=hourly(),
                very_short_burns=count("very_short_burns"),
                dhw_gas=optional("dhw_gas"),
                hysteresis_median=optional("hysteresis_median"),
                full_rate_s=optional("full_rate_s"),
                return_degree_s=optional("return_degree_s"),
                bands=bands(),
                start_split=split(),
                # W33-D14: only ``True`` holds — missing (stored before it was kept) or anything
                # else reads as not held, the day counted as before the cut-off.
                cutoff_held=data.get("cutoff_held") is True,
                water_bands=water(),
                unseen_hours=unseen(),
                gas_key=gas_source_key(),
                held_long=data.get("held_long") is True,  # W61: read as ``cutoff_held`` is
            )
        except OverflowError as err:  # a count of infinity, or a number beyond a float (I19.9)
            raise ValueError(str(err)) from err


# I19.9: what a stored day cannot be. A local day lasts 24 hours — 23 or 25 at a clock change,
# 22 or 26 where the clock moves 2 hours (the IANA zone Antarctica/Troll) —, and is kept once it
# has ended: one ending more than a day after now comes from a clock that ran ahead and came
# back, while a clock set back by up to a day keeps the days it summarised.
DAY_LENGTH_TOLERANCE_S = 2 * HOUR
AHEAD_TOLERANCE_S = DAY
# The figures that may be below zero: a temperature, a hysteresis, a return's integral. Every
# other count, time and amount is zero or more; the times and the settings are judged apart.
_SIGNED = frozenset({"outdoor_mean", "hysteresis_median", "return_degree_s"})
_APART = frozenset(
    {
        "start",
        "end",
        "settings",
        "outdoor_s",
        "hourly_starts",
        "bands",
        "start_split",
        "cutoff_held",
        "held_long",
        "water_bands",  # judged where it is read: bands that cannot be true are none (W53)
        "unseen_hours",  # judged where it is read: anything but a list of hours is none (W63)
        "gas_key",  # a text, judged where it is read (W63)
    }
)


def _wrong(value: float | None, signed: bool = False) -> bool:
    """A figure that cannot be true: not a number, endless, or below zero where it may not."""
    if value is None:
        return False
    if isinstance(value, int):  # a count: an int is always finite
        return not signed and value < 0
    return not math.isfinite(value) or (not signed and value < 0)


def _wrong_band(figures: BandFigures) -> bool:
    return any(
        _wrong(getattr(figures, item.name), item.name == "return_degree_s")
        for item in fields(figures)
    )


def _wrong_figures(day: DaySummary) -> list[str]:
    """The names of a day's figures that cannot be true, in the summary's order."""
    found = [
        item.name
        for item in fields(day)
        if item.name not in _APART and _wrong(getattr(day, item.name), item.name in _SIGNED)
    ]
    if day.outdoor_s is not None and any(_wrong(seconds) for _, seconds in day.outdoor_s):
        found.append("outdoor_s")
    if day.hourly_starts is not None and any(_wrong(starts) for starts in day.hourly_starts):
        found.append("hourly_starts")
    if day.bands is not None and any(_wrong_band(figures) for _, figures in day.bands):
        found.append("bands")
    if day.start_split is not None and any(_wrong(n) for n in astuple(day.start_split)):
        found.append("start_split")
    return found


def impossible(day: DaySummary, now: float) -> str | None:
    """I19.9: why a stored day cannot be true, the first reason found; ``None``: it can. The
    load drops such a day and keeps the rest
    (``docs/en/development/plans/plan-i19-wrong-input.md``)."""
    if not (math.isfinite(day.start) and math.isfinite(day.end)):
        return "its start or end is not a number"
    if day.end < day.start:
        return "ends before it starts"
    if abs(day.end - day.start - DAY) > DAY_LENGTH_TOLERANCE_S:
        return "not a day long"
    if day.end - now > AHEAD_TOLERANCE_S:
        return "dated in the future"
    wrong = _wrong_figures(day)
    return f"negative or not a number: {', '.join(wrong)}" if wrong else None


def settings_key(settings: Mapping[str, Any]) -> str:
    """A short key for the settings that shape a day's summary — the monitor's options, the
    parameters the user entered, which entity feeds each signal: a day summarised with others
    no longer counts."""
    text = json.dumps(settings, sort_keys=True, default=str)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def burn_search(start: float, end: float, known_until: float | None) -> tuple[float, float]:
    """Where the burns of ``[start, end)`` are looked for (P-83): ``DAY_MARGIN_S`` on each side,
    so a burn across an edge is whole, up to ``known_until`` — the moment the history reaches —
    and never short of ``end``."""
    until = end + DAY_MARGIN_S
    if known_until is not None:
        until = max(end, min(until, known_until))
    return start - DAY_MARGIN_S, until


def summarize_window(
    history: History,
    parameters: ParameterSet,
    start: float,
    end: float,
    options: MonitorOptions | None = None,
    known_until: float | None = None,
) -> MonitorSummary:
    """I18.1: what the monitor reports for a window of the Boiler page's own — a few hours, a
    day, a week. Its burns are found as a day's are (``burn_search``): one across an edge is
    whole and counts where it starts, so a window that is a complete day counts as that day's
    summary; the outdoor temperature is the one a day's summary uses (``day_outdoor``)."""
    return summarize(
        history,
        parameters,
        start,
        end,
        options,
        search=burn_search(start, end, known_until),
        outdoor=day_outdoor(history, start, end),
    )


def summarize_day(
    history: History,
    parameters: ParameterSet,
    start: float,
    end: float,
    options: MonitorOptions | None = None,
    settings: str = "",
    known_until: float | None = None,
    waters: HouseWaters = ONE_WATER,
) -> DaySummary:
    """One day of history, reduced to what adds up; ``settings``: the key of the settings;
    ``waters`` (W32): whose water the house has, for the day's water bands (W53).

    Burns are found ``DAY_MARGIN_S`` on each side of the day, up to ``known_until`` — the moment
    the history reaches (the analysis' now): a burn still running then is not followed into the
    future (P-83)."""
    opts = options or MonitorOptions()
    search = burn_search(start, end, known_until)
    until = search[1]
    outdoor_series = day_outdoor(history, start, end)
    summary = summarize(
        history, parameters, start, end, options, search=search, outdoor=outdoor_series
    )
    heating = summary.heating
    outdoor = time_weighted_mean(outdoor_series, start, end)
    heat = summary.heat_output_kwh
    condensing = summary.condensing
    return DaySummary(
        start=start,
        end=end,
        observed_s=summary.observed_s,
        starts=heating.starts,
        complete_burns=heating.complete_burns,
        short_burns=heating.short_burns,
        burn_s=heating.burn_s,
        heating_s=heating.active_s or 0.0,
        condensing_s=_part(condensing),
        condensing_basis_s=0.0 if condensing is None else condensing.basis_s,
        # Over the whole day, from its known part when that covers most of it; unknown else —
        # a stuck sensor without the weather to stand in (P-86) gives no degree-days.
        degree_days=None if summary.degree_days is None else summary.degree_days.estimated_total(),
        gas=None if summary.gas is None else summary.gas.amount,
        outdoor_mean=(outdoor.value if outdoor.known_s >= FIT_COVERAGE * (end - start) else None),
        heat_kwh=heat.amount if heat is not None and heat.complete else None,
        settings=settings,
        other_gas=summary.other_gas,
        controlled_s=duration_where(history.control_state, start, end, _controlled),
        outdoor_s=outdoor_distribution(outdoor_series, start, end),
        hourly_starts=hourly_starts(summary.burns, start, end),
        unseen_hours=unseen_hours(history.signal(Signal.FLAME), start, end),
        very_short_burns=heating.very_short_burns,
        dhw_gas=summary.dhw_gas,
        hysteresis_median=_hysteresis_median(history, summary.burns, *search),
        full_rate_s=heating.full_rate_s,
        return_degree_s=(
            None if condensing is None else (summary.mean_return or 0.0) * condensing.basis_s
        ),
        bands=day_bands(history, parameters, summary.burns, outdoor_series, (start, end), options),
        start_split=split_starts(
            classify_starts(
                history, summary.burns, start, end, opts.start_link_s, until, opts.vt_delay_s
            ),
            opts.short_burn_s,
        ),
        cutoff_held=history.cutoff_held_while_called(start, end),
        held_long=history.held_wanted_s(start, end) > HELD_LONG_S,
        water_bands=count_water_bands(
            history, parameters, start, end, opts, waters, known_until=known_until
        ),
    )


def with_water_bands(kept: DaySummary, fresh: WaterBands | None) -> DaySummary:
    """W53: a kept day that has no water bands, given those counted from its raw history now,
    nothing else of it changed; a day that has bands, or ``fresh`` of none, is returned as it is."""
    if kept.water_bands is not None or fresh is None:
        return kept
    return replace(kept, water_bands=fresh)


def day_bands(
    history: History,
    parameters: ParameterSet,
    burns: Sequence[ClassifiedBurn],
    outdoor: Series[float],
    window: tuple[float, float],
    options: MonitorOptions | None = None,
) -> tuple[tuple[int, BandFigures], ...] | None:
    """The day's heating per outdoor band: the heating burns that started in ``window``, each in
    the band of the outdoor temperature at its start — their starts, clock-hour time, burn time
    within the day, at full rate where known, and the return over it; ``None`` where that
    temperature is unknown for one of them. I22.13: a burn from the day before counts its part
    within the day — its time and the clock hours it holds, not its start — as the day's own
    figures count it, in the band of its start, or of the day's start where that is unknown."""
    opts = options or MonitorOptions()
    grouped: dict[int, list[ClassifiedBurn]] = {}
    for classified in burns:
        burn = classified.burn
        carried = burn.start < window[0] < burn.end
        if classified.kind not in CH_KINDS or not (carried or window[0] <= burn.start < window[1]):
            continue
        temperature = outdoor.value_at(burn.start)
        if temperature is None and carried:
            temperature = outdoor.value_at(window[0])
        if temperature is None:
            return None
        grouped.setdefault(band_of(temperature), []).append(classified)
    found = []
    for band, group in sorted(grouped.items()):
        stats = cycle_stats(group, 0.0, CH_KINDS, opts.short_burn_s, window)
        full = full_rate_s(history, parameters, group, opts.modulation_scale, window)
        returns = (
            return_stats(
                history.signal(Signal.RETURN), group, opts.condensing_return, window=window
            )
            if history.is_mapped(Signal.RETURN)
            else None
        )
        figures = BandFigures(
            starts=stats.starts,
            heating_s=stats.active_s or 0.0,
            burn_s=stats.burn_s,
            full_rate_s=full,
            condensing_s=0.0 if returns is None else returns.below_s,
            condensing_basis_s=0.0 if returns is None else returns.basis_s,
            return_degree_s=None if returns is None else returns.degree_s,
        )
        found.append((band, figures))
    return tuple(found)


def _hysteresis_median(
    history: History, burns: Sequence[ClassifiedBurn], start: float, end: float
) -> float | None:
    """I13.5: the median of the day's hysteresis samples — the pauses after its burns, judged
    as the drift's fast check judges them (``hysteresis_samples``); ``None`` without the flow
    or the calls for heat, or with too few pauses."""
    flow = history.signals.get(Signal.FLOW)
    demand = history.zone_calling(start, end)
    if flow is None or demand is None:
        return None
    setpoint = history.signals.get(Signal.CH_SETPOINT)
    return day_median(
        hysteresis_samples(
            flow, burns, setpoint, demand=demand, ended_by_hold=history.tells_ended()
        )
    )


def _hours_of(start: float, end: float) -> int:
    """How many hours a day ``[start, end)`` is counted in: 24, or 23 or 25 at a clock change."""
    return max(1, round((end - start) / HOUR))


def unseen_hours(flame: Series[bool], start: float, end: float) -> tuple[int, ...]:
    """W63: the hours from ``start`` — as many as ``hourly_starts`` has, the last one up to
    ``end`` — in which the flame was known for less than ``HOUR_COVERAGE`` of the hour, in
    order: an hour with no starts there may be an hour with no data. A flame signal that is not
    mapped is known nowhere, so every hour is unseen."""
    count = _hours_of(start, end)
    unseen = []
    for hour in range(count):
        begin = start + hour * HOUR
        finish = end if hour == count - 1 else begin + HOUR
        if finish <= begin:
            continue
        if known_duration(flame, begin, finish) < HOUR_COVERAGE * (finish - begin):
            unseen.append(hour)
    return tuple(unseen)


def hourly_starts(burns: Sequence[ClassifiedBurn], start: float, end: float) -> tuple[int, ...]:
    """I10.7: the heating burns whose start was seen in ``[start, end)``, counted in each hour
    from ``start`` — the starts the day counts (``cycle_stats``), hour by hour."""
    counts = [0] * _hours_of(start, end)
    for classified in burns:
        burn = classified.burn
        if classified.kind in CH_KINDS and burn.start_seen and start <= burn.start < end:
            counts[min(len(counts) - 1, int((burn.start - start) // HOUR))] += 1
    return tuple(counts)


def _controlled(state: str) -> bool:
    return state in CONTROLLED_MODES


def outdoor_distribution(outdoor: Series[float], start: float, end: float) -> OutdoorSeconds:
    """P-91: the seconds of ``[start, end)`` at each whole °C of outdoor temperature — rounded
    to the nearest, ``OUTDOOR_LOW`` and ``OUTDOOR_HIGH`` taking what lies beyond — in order;
    empty where the temperature is known nowhere."""
    seconds: dict[int, float] = {}
    for segment in outdoor.segments(start, end):
        if segment.value is None:
            continue
        whole = min(OUTDOOR_HIGH, max(OUTDOOR_LOW, math.floor(segment.value + 0.5)))
        seconds[whole] = seconds.get(whole, 0.0) + segment.duration
    return tuple(sorted(seconds.items()))


def day_outdoor(history: History, start: float, end: float) -> Series[float]:
    """The outdoor temperature a day's summary uses (P-86): the boiler's sensor, with the
    weather entity where the sensor is unknown — unless ``check_outdoor`` finds the sensor stuck
    over that day: then the weather alone, and where the weather is not known either, the day's
    outdoor temperature is unknown. Without the weather a sensor cannot be found stuck and is
    used as it is."""
    sensor = history.signals.get(Signal.OUTDOOR)
    weather = history.weather
    if (
        sensor is not None
        and len(sensor)
        and len(weather)
        and check_outdoor(sensor, weather, start, end).status is OutdoorStatus.STUCK
    ):
        return weather
    return history.outdoor()


def day_settled(history: History, start: float, end: float, now: float) -> bool:
    """P-83: whether the day ``[start, end)`` may be summarised at ``now`` — no burn that started
    in it is still running (its length and time would be cut), or ``DAY_SETTLE_S`` have passed
    since its end, whichever comes first. A flame that is unknown now runs nothing to wait
    for: the burn it hides ended unseen."""
    if now >= end + DAY_SETTLE_S:
        return True
    flame = history.signal(Signal.FLAME)
    return not any(
        start <= burn.start < end and not burn.end_seen and burn.end >= now
        for burn in find_burns(flame, start - DAY_MARGIN_S, now)
    )


def keep_known_control(day: DaySummary, before: DaySummary | None) -> DaySummary:
    """A day summarised again (with other settings) keeps the time under control its earlier
    summary found: a past day's control does not change, and the recorder may no longer tell it
    — control since removed, its sensor gone (P-96). So does a day the outdoor cut-off held
    while VT called (W33-D14): its series is kept only in the plugin's history and that
    history's copy, which a new plugin version or a full read of the recorder no longer has. And so
    does one on which wanted heat was held back for long (W61)."""
    if before is not None and before.cutoff_held and not day.cutoff_held:
        day = replace(day, cutoff_held=True)
    if before is not None and before.held_long and not day.held_long:
        day = replace(day, held_long=True)
    if before is None or before.controlled_s is None:
        return day
    if day.controlled_s is not None and day.controlled_s >= before.controlled_s:
        return day
    return replace(day, controlled_s=before.controlled_s)


def fit_points(days: Sequence[DaySummary]) -> list[DayPoint]:
    """Every kept day the building fit can use."""
    return [point for day in days if (point := day.fit_point) is not None]


def fit_building(
    days: Sequence[DaySummary],
    threshold: Estimate,
    at: float,
    since: Mapping[ParameterKey, float] | None = None,
) -> LoadFit | None:
    """The building fit over the kept days, ``threshold`` the one in use. ``since``: where the
    user reset a measured value (P-90), the moment it happened — that value is fitted from the
    days that start from then on only; the loss and the threshold are fitted apart where their
    moments differ, so each reset forgets only its own value."""
    since = since or {}
    loss_from = since.get(ParameterKey.LOSS_COEFFICIENT, -math.inf)
    threshold_from = since.get(ParameterKey.HEATING_THRESHOLD, -math.inf)
    loss_fit = fit_daily_load(_points_since(days, loss_from), threshold, at)
    if threshold_from == loss_from:
        return loss_fit
    threshold_fit = fit_daily_load(_points_since(days, threshold_from), threshold, at)
    loss = None if loss_fit is None else loss_fit.loss
    fitted = None if threshold_fit is None else threshold_fit.threshold
    basis = loss_fit or threshold_fit
    if basis is None or (loss is None and fitted is None):
        return None
    return LoadFit(loss, fitted, basis.days, basis.quality)


def early_values(
    days: Sequence[DaySummary],
    threshold: Estimate,
    since: Mapping[ParameterKey, float] | None = None,
) -> dict[ParameterKey, EarlyValue]:
    """W34: the early loss and the early heating threshold (``early_building``) over the kept
    days, ``threshold`` the one in use. Each value by its own ``since``, as ``fit_building``'s:
    the days that start from the moment the user reset that value on only — so a reset of one
    leaves the other's days as they were. For showing only: never an ``Estimate`` of the
    parameter set."""
    since = since or {}
    loss_from = since.get(ParameterKey.LOSS_COEFFICIENT, -math.inf)
    threshold_from = since.get(ParameterKey.HEATING_THRESHOLD, -math.inf)
    loss, where = early_building(_points_since(days, loss_from), threshold)
    if threshold_from != loss_from:
        _, where = early_building(_points_since(days, threshold_from), threshold)
    return {ParameterKey.LOSS_COEFFICIENT: loss, ParameterKey.HEATING_THRESHOLD: where}


def _points_since(days: Sequence[DaySummary], since: float) -> list[DayPoint]:
    return fit_points([day for day in days if day.start >= since])


def _part(share: Share | None) -> float:
    if share is None or share.value is None:
        return 0.0
    return share.value * share.basis_s


def diagnosis_over_days(
    days: Sequence[DaySummary],
    options: DiagnosisOptions | None = None,
    window_days: int | None = None,
    current: DaySummary | None = None,
    *,
    load: LoadBasis | None = None,
    burner_signal: bool = True,
    condensing_return: float = DEFAULT_CONDENSING_RETURN,
    breaks: BreakBands | None = None,
) -> DiagnosisResult:
    """The diagnosis over the latest ``window_days`` complete days with data (all of them by
    default), and ``current``, the day under way, on top: its first hours must not take one of
    the window's days, which left the diagnosis short every night. Every day counts, with or
    without control — the diagnosis shows the boiler's state now, which control would leave
    stale otherwise — and the days of the window under control an hour or more, today's too,
    are counted (P-96, I15.3). The load share comes from every day's outdoor temperatures — the
    stored season, not the window: one month's share can differ from the season's by a factor
    of 2 (the Ecodesign reference seasons) — with ``load``, the model and minimum power of now
    (P-91); days kept before the temperatures were leave the load check. The start loss uses
    each day's burn time at full rate where it was kept, else its burn time; the mean return the
    days that kept its integral; ``condensing_return`` is the return below which the boiler
    condenses, shown beside the share. Where every day of the window kept its bands, the
    starts, the start loss, the condensing share and the mean return are weighed by outdoor
    band to the reference season, and the load always (``core.season``). The diagnosis is
    provisional on fewer than 21 days with heating in the window, or on less than 60 % of the
    season seen, or without bands. ``burner_signal``: whether a flame signal is mapped
    (S-43). I20.2: the load reason says the days its share is taken over — the kept days with
    outdoor temperatures — and the days of the window its mean burn covers; ``breaks``, the
    breaks of the history kept by cause (``core.breaks``), name what leads where the load is
    often below the boiler's lowest output, and go with the result. I22: the result says which
    method the starts were judged by and why it is provisional; the mean return and the starts
    by trigger say the days they cover; it keeps each kept day's end, so the days read back
    before monitoring began are told (``DiagnosisResult.days_read_back``)."""
    with_data = sorted((d for d in days if d.has_data), key=lambda d: d.start)
    chosen = with_data if window_days is None else with_data[-window_days:]
    kept = with_data
    if current is not None and current.has_data:
        kept = [*with_data, current]
        chosen = [*chosen, current]
    observed = sum(d.observed_s for d in chosen)
    scaled = any(d.full_rate_s is not None for d in chosen)
    heating = CycleStats(
        observed_s=observed,
        starts=sum(d.starts for d in chosen),
        complete_burns=sum(d.complete_burns for d in chosen),
        burn_s=sum(d.burn_s for d in chosen),
        median_burn_s=None,
        p10_burn_s=None,
        p90_burn_s=None,
        short_burns=sum(d.short_burns for d in chosen),
        active_s=sum(d.heating_s for d in chosen),
        # I13.5: over the days that counted them — those kept before did not.
        very_short_burns=sum(d.very_short_burns or 0 for d in chosen),
        very_short_basis=sum(d.complete_burns for d in chosen if d.very_short_burns is not None),
        # A day without its time at full rate counts its burn time, as at full rate.
        full_rate_s=(
            sum(d.burn_s if d.full_rate_s is None else d.full_rate_s for d in chosen)
            if scaled
            else None
        ),
    )
    basis = sum(d.condensing_basis_s for d in chosen)
    condensing = (
        Share(sum(d.condensing_s for d in chosen) / basis if basis > 0 else None, basis)
        if basis > 0
        else None
    )
    returned = [d for d in chosen if d.return_degree_s is not None]
    return_basis = sum(d.condensing_basis_s for d in returned)
    mean_return = (
        sum(d.return_degree_s or 0.0 for d in returned) / return_basis if return_basis > 0 else None
    )
    weights, reference = reference_weights([(d.start, d.end, d.outdoor_s or ()) for d in kept])
    banded = bool(chosen) and all(d.bands is not None and d.outdoor_s is not None for d in chosen)
    season = (
        weigh(
            [d.bands or () for d in chosen], [d.outdoor_s or () for d in chosen], weights, reference
        )
        if banded
        else None
    )
    rests_on = load or LoadBasis()
    distributions = [d.outdoor_s for d in kept if d.outdoor_s is not None]
    load_share = (
        banded_load_share(
            chain.from_iterable(distributions), rests_on.model, rests_on.min_power_kw, weights
        )
        if rests_on.model is not None and rests_on.min_power_kw is not None and distributions
        else None
    )
    splits = [d.start_split for d in chosen if d.start_split is not None]
    result = assess(
        observed,
        heating,
        condensing,
        load_share,
        options,
        # "Estimate only" where the model alone was lacking: outdoor temperatures were known.
        load_estimate_only=rests_on.estimate_only and any(distributions),
        burner_signal=burner_signal,
        mean_return=mean_return,
        min_to_design=rests_on.min_to_design,
        heating_days=sum(1 for d in chosen if d.burn_s > 0),
        season=season,
        condensing_return=condensing_return,
        crossover=rests_on.crossover,
        min_power_kw=rests_on.min_power_kw,
        # I16.4: the starts by trigger, over the days that kept them.
        start_split=sum(splits, StartSplit()) if splits else None,
        breaks=breaks,
        season_days=sum(1 for seconds in distributions if seconds),
        window_days=len(chosen),
        # I22.12: the days the mean return and the starts by trigger cover.
        mean_return_days=len(returned),
        triggers_days=len(splits),
    )
    return replace(
        result,
        days_under_control=sum(1 for d in chosen if d.under_control),
        breaks=breaks,
        # I22.14: so the days read back before monitoring began are told apart.
        kept_day_ends=tuple(d.end for d in with_data),
    )


__all__ = [
    "CH_KINDS",
    "KEEP_DAYS",
    "DaySummary",
    "diagnosis_over_days",
    "early_values",
    "fit_building",
    "outdoor_distribution",
    "summarize_day",
    "unseen_hours",
    "with_water_bands",
]


def days_to_summarise(
    windows: Sequence[tuple[float, float]],
    kept: Mapping[float, Any],
    settings: str,
    again_from: float,
) -> list[tuple[float, float]]:
    """I14.19: of ``windows`` (each day's start and end), those to read from the recorder — a day
    with no summary, or with one made under other settings that starts at ``again_from`` or
    later; an older day keeps the summary it has."""
    found = []
    for window in windows:
        day = kept.get(window[0])
        if day is None or (day.settings != settings and window[0] >= again_from):
            found.append(window)
    return found
