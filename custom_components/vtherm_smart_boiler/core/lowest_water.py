"""What the monitor shows about the water's lowest temperature and about the wall thermostat on a
gateway (X6): evidence and a suggestion, an estimate beside it, a fallback shown and warned —
nothing here changes a setting or writes anything.

The lowest water temperature (decision 2, S-02, S-56) is one setting the user enters, like a
point of the curve; 0.2.2 only suggests. The suggestion is shown as the "minimum flow temperature
for mild weather" (I20.6, the makers' term: Vaillant's "minimum flow temperature"): the flow below
which the radiators cannot take the boiler's minimum output, so in mild weather the boiler must
cycle.

The evidence (W53, W54) is the days' water bands (``core.water_bands``): per day and per band of
2 K of the setpoint a burn started at, the heating burns looked at, of them those known short
(shorter than the monitor's short burn, 10 min, and held to the rest of its rules) and those
undecided — neither long nor known short. Which is which is told there. The days are the last
``WINDOW_DAYS`` (28, the diagnosis's window); where the plugin sets the water, a band short of the
diagnosis's number of burns (20) takes older days back, up to ``PLUGIN_REACH_DAYS`` (180, a winter
half-year), so autumn's mild weather still speaks in January — where a device sets the water,
never: the plugin cannot know that the user raised it there. Where the plugin sets the water, a
band that lies whole below the lowest water set is left out (that water cannot come again), and
every band counts only the days begun since the setting was last changed
(``SuggestionContext.lowest_since``; unknown: every day of the window): older burns came in other
weather and would call a raise good that nothing has tried yet, or ask for the next step at once.
In a house with more than one water (W32) the plugin's list is the main curve's, a device's list is
that of the hours the boiler was held by another device.

What is judged: the coldest band with at least 20 burns (of every kind). Each band has two shares:
the least, the burns known short over all of them, and the most, those and the undecided over all
of them. A band is good where its most is at most half (``SHORT_SHARE``), mostly short where its
least is above half; else it is not known. The coldest band good is good enough. Mostly short, with
a warmer band with at least 20 burns that is good, the suggestion is one step, the judged band's
upper edge — never above ``SUGGESTION_CEILING`` nor closer than ``UNDER_CAPS_K`` below the lowest
cap, and none when that is not above the band's lower edge or the lowest water set —; the good
band's own temperature is no floor: warm bands come from cold weather, when burns are long anyway,
and the next step needs new evidence. Mostly short, and every warmer band with enough burns mostly
short too, or none, is ``short_everywhere``: nothing seen says warmer water would help, the cause
may be the rooms' control or a boiler too large. Anything else is ``undecided``, with no value: the
band it names is the one not known — the coldest, or the first warmer one. No band with 20 burns is
``no_data``, with the fullest band's count. An older day helps only a band short of 20 burns of
every kind. Nothing heats while a stand-alone gateway is handed back: no suggestion then.

Beside it, as information only, an "about" estimate from the boiler's minimum power (W53, Q3.4):
the curve's own water, its parallel shift included, at the outdoor temperature where the house
needs that power — ``curve.flow(model.outdoor_at_load(P_min))``, the model being the diagnosis's
own (both building values must count) — only with the minimum power entered, a model and an
entered curve, never for a boiler that does not condense. It assumes the curve just keeps the rooms
warm there with the valves open, so it is no bound either way and never the suggestion. The
boiler's reported bounds for its maximum CH setpoint (OpenTherm ID 49) are not its minimum flow
temperature and are never used as one (Q3.2).

The wall thermostat on a gateway (with an OpenTherm thermostat): the temperature it keeps after
a hand-back, from the optional "wired thermostat setpoint" signal, warned when that is not mapped,
unknown or below ``WALL_THERMOSTAT_LOW``; its repair issue follows once it has been low or
unknown for ``WALL_THERMOSTAT_ISSUE_S``.

Every number here is provisional — the plugin's own choice, as K4 (closed on 2026-12-08) left it
(``docs/en/specification/scope.md``'s fixed values, S-37).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from enum import StrEnum

from .building import LoadModel
from .curve import HeatingCurve
from .daily import DaySummary
from .monitor import MonitorOptions
from .parameters import ParameterKey, ParameterSet, Source
from .signals import Signal
from .water_bands import BAND_WIDTH, WaterBand
from .water_source import MAIN_GROUP, ONE_WATER, HouseWaters

DAY = 86400.0
# Provisional, K4 (S-37) — the suggestion's evidence:
WINDOW_DAYS = 28  # the days the evidence is taken from, the diagnosis's window
PLUGIN_REACH_DAYS = 180  # a band short of burns takes days this far back, where the plugin sets it
# At most this share of a band's burns short, undecided ones taken as short: it is good; more than
# this share known short: it is mostly short.
SHORT_SHARE = 0.5
UNDER_CAPS_K = 2.0  # the suggestion never closer than this below the lowest cap
# ... nor above 50 °C, the setting's upper end until 2026-11-30: a condensing boiler's return
# then stays under its dew point (55 °C), and a boiler that does not condense takes its
# manual's value, which the suggestion never replaces.
SUGGESTION_CEILING = 50.0
STEP_K = 0.5  # values are shown on this grid
# The wall thermostat on a gateway: below this the house cools after a hand-back — 18 °C, the WHO
# Housing and health guidelines' lowest indoor temperature in the cold season (2018, ch. 4; the
# owner's decision of 2026-11-30). Its repair issue once low or unknown this long (provisional,
# K4).
WALL_THERMOSTAT_LOW = 18.0
WALL_THERMOSTAT_ISSUE_S = 30 * 60.0


class SuggestionState(StrEnum):
    SUGGESTION = "suggestion"  # the judged band is mostly short, a warmer one is good: a value
    GOOD_ENOUGH = "good_enough"  # the coldest band with enough burns is good (not short either way)
    # Every band with enough burns is mostly short: nothing seen says warmer water would help.
    SHORT_EVERYWHERE = "short_everywhere"
    # The band judged is neither good nor mostly short: too many of its burns cannot be judged.
    UNDECIDED = "undecided"
    NO_DATA = "no_data"  # no band with enough burns
    INACTIVE = "inactive"  # a signal it needs is missing: named in ``missing``
    # Nothing heats (a stand-alone gateway with control off), or no step fits under the caps.
    NOT_APPLICABLE = "not_applicable"


class SetpointSource(StrEnum):
    """Where the setpoint in force at a burn's start comes from."""

    CH_SETPOINT = "ch_setpoint"  # the boiler's CH setpoint signal, where mapped
    READ_BACK = "read_back"  # under control: the control's setpoint read-back


class WaterSetBy(StrEnum):
    PLUGIN = "plugin"  # the plugin's control sets the water: the setting's own suggestion
    DEVICE = "device"  # the boiler's own curve, a thermostat or another device sets it


class EstimateGap(StrEnum):
    """Why there is no estimate from the boiler's minimum power (the input named)."""

    MIN_POWER = "boiler_min_power"  # the boiler's minimum power not entered
    DESIGN_LOAD = "design_load"  # the house's load model not trusted: both building values
    CURVE = "curve"  # no curve entered
    MIN_POWER_NOT_BELOW_LOAD = "min_power_not_below_load"  # the crossover is not in the curve
    NOT_CONDENSING = "not_condensing"  # its manual's minimum governs, far higher


@dataclass(frozen=True, slots=True)
class PowerEstimate:
    """The "about" estimate from the boiler's minimum power, °C; ``None`` with its gap.
    ``outdoor``: the outdoor temperature, °C, the curve was read at (the crossover)."""

    value: float | None = None
    gap: EstimateGap | None = None
    outdoor: float | None = None


@dataclass(frozen=True, slots=True)
class SuggestionContext:
    """What the evidence is judged against: who sets the water now; the lowest water
    temperature set (needed where the plugin sets it) and since when it has been set; the caps
    known — the highest water temperature, the circuit's and the boiler's maximum; whether
    nothing heats (a stand-alone gateway with control off); the estimate carried beside the
    suggestion; whose water the house has (W32). ``lowest_since``: the moment the lowest water
    set was last changed, ``None`` where not known — then every day of the window counts."""

    set_by: WaterSetBy = WaterSetBy.DEVICE
    lowest: float | None = None
    caps: tuple[float, ...] = ()
    nothing_heats: bool = False
    estimate: PowerEstimate | None = None
    waters: HouseWaters = ONE_WATER
    lowest_since: float | None = None

    def __post_init__(self) -> None:
        if self.set_by is WaterSetBy.PLUGIN and self.lowest is None:
            raise ValueError("where the plugin sets the water, its lowest temperature is needed")


@dataclass(frozen=True, slots=True)
class LowestWaterSuggestion:
    """The suggestion and its evidence. ``value``: °C, only in the state ``suggestion``.
    ``reference`` and ``reference_to``: the judged band's edges — the fullest band's for
    ``no_data``; ``counted``, ``short`` and ``undecided``: its burns (``counted`` of every kind).
    ``bands``: every band that holds burns, by its lower edge. ``window_days``: how far back the
    days of the reference band reach."""

    state: SuggestionState
    value: float | None = None
    counted: int = 0
    short: int = 0
    undecided: int = 0
    reference: float | None = None
    reference_to: float | None = None
    source: SetpointSource | None = None
    set_by: WaterSetBy = WaterSetBy.DEVICE
    missing: tuple[str, ...] = ()
    window_days: int = WINDOW_DAYS
    short_burn_s: float = 600.0
    estimate: PowerEstimate | None = None
    # W32: the group whose water it speaks of — the main curve's, where the plugin sets the water
    # and the house has more than one; ``None``: the house's one, or the device's.
    group: str | None = None
    bands: tuple[WaterBand, ...] = ()
    band_burns_needed: int = 20

    @property
    def short_share(self) -> float | None:
        """The share of the counted burns known short (the least share); ``None`` without any."""
        return None if self.counted == 0 else self.short / self.counted


def _round_down(value: float) -> float:
    return math.floor(value / STEP_K + 1e-9) * STEP_K


@dataclass(slots=True)
class _Tally:
    """One band's burns summed over the days used, and the oldest of those days."""

    counted: int = 0
    short: int = 0
    undecided: int = 0
    oldest: float | None = None

    def add(self, day_start: float, band: WaterBand) -> None:
        self.counted += band.counted
        self.short += band.short
        self.undecided += band.undecided
        self.oldest = day_start if self.oldest is None else min(self.oldest, day_start)


def _tally_bands(
    days: Sequence[DaySummary],
    now: float,
    context: SuggestionContext,
    needed: int,
) -> dict[int, _Tally]:
    """Each band's burns over the days the evidence takes (see the module's text). Days without
    bands say nothing here; the plugin's list is the main curve's, a device's the device's."""
    plugin = context.set_by is WaterSetBy.PLUGIN
    reach = PLUGIN_REACH_DAYS if plugin else WINDOW_DAYS
    per_band: dict[int, list[tuple[float, WaterBand]]] = {}
    for day in sorted(days, key=lambda d: d.start, reverse=True):  # the newest first
        if day.water_bands is None or day.start < now - reach * DAY:
            continue
        for band in day.water_bands.main if plugin else day.water_bands.device:
            if band.counted > 0:
                per_band.setdefault(band.low, []).append((day.start, band))
    lowest, since = context.lowest, context.lowest_since
    tallies: dict[int, _Tally] = {}
    for low, entries in per_band.items():
        if plugin and lowest is not None and low + BAND_WIDTH <= lowest:
            continue  # lies whole below the lowest water set: that water cannot come again
        if plugin and since is not None:
            # After a change of the setting, every band counts only the days begun since.
            entries = [entry for entry in entries if entry[0] >= since]
        tally = _Tally()
        for day_start, band in entries:
            recent = day_start >= now - WINDOW_DAYS * DAY
            if not recent and not (plugin and tally.counted < needed):
                break  # older days help a band short of burns, only where the plugin sets it
            tally.add(day_start, band)
        if tally.counted > 0:
            tallies[low] = tally
    return tallies


def suggest_lowest_water(
    days: Sequence[DaySummary],
    source: SetpointSource | None,
    missing: tuple[str, ...],
    now: float,
    options: MonitorOptions,
    context: SuggestionContext,
) -> LowestWaterSuggestion:
    """What the days' water bands suggest (see the module's text). ``days``: the complete days
    kept, already filtered by the settings key. ``source``: where the setpoint comes from
    (``None``: nowhere — inactive); ``missing``: the signals the evidence needs that are not
    mapped, by name."""
    plugin = context.set_by is WaterSetBy.PLUGIN
    needed = options.diagnosis.min_heating_burns
    base = LowestWaterSuggestion(
        SuggestionState.NOT_APPLICABLE,
        source=source,
        set_by=context.set_by,
        short_burn_s=options.short_burn_s,
        estimate=context.estimate,
        # W32: with more than one water, the lowest water set is judged by the main curve's hours
        # and rooms; what another device sets, by the hours control did not hold the boiler.
        group=MAIN_GROUP if plugin and context.waters.several else None,
        band_burns_needed=needed,
    )
    if context.nothing_heats:
        return base  # nothing heats: nothing to suggest, whatever is missing
    if missing or source is None:
        return _with(
            base, state=SuggestionState.INACTIVE, missing=missing or (Signal.CH_SETPOINT.value,)
        )
    tallies = _tally_bands(days, now, context, needed)
    bands = tuple(
        WaterBand(low, t.counted, t.short, t.undecided) for low, t in sorted(tallies.items())
    )
    found = _with(base, bands=bands)
    enough = [band for band in bands if band.counted >= needed]
    if not enough:
        fullest = max(bands, key=lambda band: (band.counted, -band.low), default=None)
        if fullest is None:
            return _with(found, state=SuggestionState.NO_DATA)
        return _with(_judged(found, fullest, tallies, now), state=SuggestionState.NO_DATA)
    coldest, warmer = enough[0], enough[1:]
    judged = _judged(found, coldest, tallies, now)
    if _good(coldest):
        return _with(judged, state=SuggestionState.GOOD_ENOUGH)
    if not _mostly_short(coldest):
        return _with(judged, state=SuggestionState.UNDECIDED)  # the coldest is not known
    if any(_good(band) for band in warmer):
        value = _suggested(coldest, context)
        if value is None:
            return judged  # no step fits under the caps, or none above what is set
        return _with(judged, state=SuggestionState.SUGGESTION, value=value)
    unknown = next((band for band in warmer if not _mostly_short(band)), None)
    if unknown is None:
        return _with(judged, state=SuggestionState.SHORT_EVERYWHERE)
    return _with(_judged(found, unknown, tallies, now), state=SuggestionState.UNDECIDED)


def _mostly_short(band: WaterBand) -> bool:
    """More than half of the burns known short, the undecided ones not counted."""
    share = band.least_short_share
    return share is not None and share > SHORT_SHARE


def _good(band: WaterBand) -> bool:
    """At most half of the burns short, every undecided one taken as short."""
    share = band.most_short_share
    return share is not None and share <= SHORT_SHARE


def _judged(
    found: LowestWaterSuggestion, band: WaterBand, tallies: dict[int, _Tally], now: float
) -> LowestWaterSuggestion:
    """``found`` with ``band`` as its reference: its edges, its burns and the days they reach."""
    oldest = tallies[band.low].oldest
    days = WINDOW_DAYS if oldest is None else max(1, math.ceil((now - oldest) / DAY))
    return _with(
        found,
        counted=band.counted,
        short=band.short,
        undecided=band.undecided,
        reference=float(band.low),
        reference_to=float(band.high),
        window_days=days,
    )


class IssueOutcome(StrEnum):
    """I24.1: what the suggestion's repair issue does after an analysis. One issue, whoever sets
    the water: its wording follows ``set_by`` in place, so the user's "Ignore" holds."""

    SHOW = "show"  # a value suggested: raised, or brought up to date — its wording included
    KEEP = "keep"  # nothing to judge now: left as it is
    DROP = "drop"  # judged gone for a lasting reason


def issue_outcome(
    suggestion: LowestWaterSuggestion, context: SuggestionContext, *, source_away: bool = False
) -> IssueOutcome:
    """The issue after ``suggestion`` (I24.1, review of I24 finding 2). Shown while it suggests
    a value. Left as it is while nothing can be judged: nothing heats (a stand-alone gateway
    with control off), or the setpoint's only source is away for now (``source_away``: the
    control's own read-back, which counts only while control sets the water, with control
    switched off). Dropped for a lasting reason: good enough, short at every water temperature
    seen, burns that cannot be judged (``undecided``), too few burns in any band, no step under
    the caps, a flame or flow not mapped, no setpoint source."""
    state = suggestion.state
    if (
        state is SuggestionState.SUGGESTION
        and suggestion.value is not None
        and suggestion.reference is not None
    ):
        return IssueOutcome.SHOW
    if state is SuggestionState.NOT_APPLICABLE and context.nothing_heats:
        return IssueOutcome.KEEP
    if (
        state is SuggestionState.INACTIVE
        and source_away
        and set(suggestion.missing) == {Signal.CH_SETPOINT.value}
    ):
        return IssueOutcome.KEEP
    return IssueOutcome.DROP


def _suggested(band: WaterBand, context: SuggestionContext) -> float | None:
    """The judged band's upper edge, under the caps; ``None`` when that is not above the band's
    lower edge or, where the plugin sets the water, not above the lowest water set."""
    ceiling = min((*(cap - UNDER_CAPS_K for cap in context.caps), SUGGESTION_CEILING))
    value = min(float(band.high), _round_down(ceiling))
    if value <= band.low or (context.lowest is not None and value <= context.lowest):
        return None
    return value


def _with(result: LowestWaterSuggestion, **changes: object) -> LowestWaterSuggestion:
    return replace(result, **changes)  # type: ignore[arg-type]


# --- the estimate from the boiler's minimum power (W53, Q3.4) -------------------------------------


def estimate_from_power(
    min_power_kw: float | None,
    model: LoadModel | None,
    curve: HeatingCurve | None,
    *,
    condensing: bool,
) -> PowerEstimate:
    """``curve.flow(model.outdoor_at_load(min_power_kw))``, rounded to 0.5 °C — the curve's own
    water, its shift included, where the house needs the boiler's lowest power. ``model``: the
    diagnosis's own (``building.trusted_load_model``). Never for a boiler that does not condense;
    ``None`` with the first gap: the minimum power not entered, no curve, no trusted model, the
    crossover not above the curve's design outdoor temperature (the minimum at or above the
    design load: there is no point of the curve to read)."""
    if not condensing:
        return PowerEstimate(gap=EstimateGap.NOT_CONDENSING)
    if min_power_kw is None or not math.isfinite(min_power_kw) or min_power_kw <= 0:
        return PowerEstimate(gap=EstimateGap.MIN_POWER)
    if curve is None:
        return PowerEstimate(gap=EstimateGap.CURVE)
    if model is None or model.loss_coefficient <= 0:
        return PowerEstimate(gap=EstimateGap.DESIGN_LOAD)
    outdoor = model.outdoor_at_load(min_power_kw)
    if not math.isfinite(outdoor) or outdoor <= curve.design_outdoor:
        return PowerEstimate(gap=EstimateGap.MIN_POWER_NOT_BELOW_LOAD)
    return PowerEstimate(round(curve.flow(outdoor) / STEP_K) * STEP_K, outdoor=round(outdoor, 1))


def entered_min_power(parameters: ParameterSet) -> float | None:
    """The boiler's minimum power as the user entered it (no reading from the boiler in 0.2.2)."""
    entered = parameters.get(ParameterKey.BOILER_MIN_POWER).estimate(Source.ENTERED)
    return None if entered is None else entered.value


# --- the wall thermostat on a gateway -----------------------------------------------------------


class WallWarning(StrEnum):
    NOT_MAPPED = "not_mapped"  # its setpoint signal is not mapped: not known
    UNKNOWN = "unknown"  # mapped, but it reports no setpoint
    LOW = "low"  # below ``WALL_THERMOSTAT_LOW``: the house cools after a hand-back


@dataclass(frozen=True, slots=True)
class WallFallback:
    """What the wall thermostat keeps after a hand-back, °C, and the warning about it."""

    setpoint: float | None
    warning: WallWarning | None


def wall_thermostat_fallback(mapped: bool, value: float | None) -> WallFallback:
    """The wall thermostat's own setting as its signal shows it, and the warning: not mapped,
    unknown, or below ``WALL_THERMOSTAT_LOW``."""
    if not mapped:
        return WallFallback(None, WallWarning.NOT_MAPPED)
    if value is None:
        return WallFallback(None, WallWarning.UNKNOWN)
    return WallFallback(value, WallWarning.LOW if value < WALL_THERMOSTAT_LOW else None)


def wall_warning_since(previous: float | None, fallback: WallFallback, now: float) -> float | None:
    """Since when the mapped value has been low or unknown — one stretch, whichever of the two;
    ``None`` while it is fine or not mapped (no issue for that: nothing is known). A moment
    later than now (the clock set back) counts as now."""
    if fallback.warning not in (WallWarning.LOW, WallWarning.UNKNOWN):
        return None
    if previous is None or previous > now:
        return now
    return previous


def wall_issue_due(since: float | None, now: float) -> bool:
    return since is not None and now - since >= WALL_THERMOSTAT_ISSUE_S
