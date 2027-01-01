"""The boiler diagnosis: how the boiler runs, from its own figures — fine, worth a look, or not
enough data yet — always with reasons.

I15.3 (the owner's decision of 2026-11-30, option A): this was the "control verdict" of the days
the plugin only watched the boiler — "worth enabling" or not. A control plugin does not argue
against itself: the yes or no about control went; the figures stay as a diagnostic screen. The
diagnosis says nothing on control, and control does not read it. It covers every day with data,
whether the plugin controlled the boiler or not — it shows the boiler's state now — and counts
the days under control.

Too little data gives "not enough data". Every finding — frequent starts, fuel lost to starts,
little condensing, a building load often below the boiler's minimum power with fast cycles or a
boiler too large — is a problem that makes the boiler "worth a look"; every reason carries its
value and limit, and the figures its text needs, so the user sees why. "Fine" needs enough
checks made — 3 of 4, 2 of 3 for a boiler not built to condense (S-32) — otherwise it is "not
enough data" too, with the count. The load check counts only with a trusted building model
(S-17), and without a burner signal there is no diagnosis (S-43). Only heating burns count
(``metrics.CH_KINDS``). Beside the reasons, the boiler's lowest and highest output and the
house's design load (``Sizing``, I13.4).

The owner's decision of 2026-11-30 ("we update according to the publications",
``research/2026-11-30-verdict-literature.md`` and ``research/2026-11-30-deep-monitor-values.md``):
short burns are judged by the fuel their starts cost (the EST/GASTEC trial's model), not by their
share; a load often below the boiler's minimum is information, a problem only where the minimum
is half the design load or more (Bennett and Elwell 2020) or the boiler cycles fast (HEM-VAL-05);
"good condensing" is set by the fuel (Butcher 2004), the mean return shown beside it (SAP 10.2);
a diagnosis on fewer than 21 heating days is provisional (the TEST trial of heat-loss meters). The
checks that depend on the weather are weighed to a reference season by outdoor band
(``core.season``), and a diagnosis that has not seen enough of that season is provisional too.

I20.2 (the owner's decisions of 2026-12-06): the load share is taken over the season kept
(P-91), the mean burn beside it over the diagnosis's window — each reason says its own span
(``season_days``, ``window_days``). Where the breaks of the history kept are looked at
(``core.breaks``), a load often below the boiler's lowest output says "mild days" only where the
boiler's own breaks above the crossover lead; otherwise it names the cause that leads — the
rooms' control (the rests and short gaps in the call), the water warmer than the rooms need (the
boiler cycling under a call at or below the crossover, the rooms at their setpoint), or the
water too cold (the boiler cycling under a call with a room short) — or none. A boiler too large
for mild days is its size, whatever the week.

I16.4 (the owner's decision 5 of 2026-12-01): the starts row carries the window's starts split by
their trigger (``core.starts``), over the days that kept it; where the starts are frequent or in
between, their likely cause — the burner's own restarts read against the load share: often
below the boiler's lowest output points to that output, rarely to the water, in between or
unknown both.

I22 (the production check of 2026-12-08): the diagnosis says which method its starts were judged
by — weighed to the season, or as measured where a day of the window kept no bands — and why it
is provisional; the mean return and the starts by trigger say the days they cover, and the
result keeps each kept day's end, so the days read back from the recorder before monitoring
began are told apart.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from enum import StrEnum

from .breaks import BreakBands, Lead
from .building import LoadModel, trusted, trusted_load_model
from .metrics import DEFAULT_CONDENSING_RETURN, CycleStats, Share
from .parameters import ParameterKey, ParameterSet
from .season import FIRM_SEASON_SEEN, Season, SeasonReference
from .series import Series
from .starts import Cause, StartSplit, starts_cause

DAY = 86400.0
# Share of the monitoring days that must hold known data: a restart's seconds of unknown state
# must not keep the diagnosis away for ever.
MIN_COVERAGE = 0.9
# The least a share must rest on to decide anything, as the burn statistics need 20 burns.
MIN_CONDENSING_BASIS_S = 10 * 3600.0  # heating burn time with the return known
MIN_LOAD_BASIS_S = 86400.0  # heating-season time with the load known
# S-32: the checks made — starts, the fuel lost to starts, condensing, load — "fine" needs: all
# but one. The plugin's own choice (provisional, K4): no publication sets a rule for how many
# checks a judgement needs (searched: ASHRAE Guideline 14, IPMVP, the TEST trial, the SMETER
# guide, CEE 2016, IEA EBC Annex 71; research/2026-11-30-deep-monitor-values.md §8).
CHECKS_NEEDED_CONDENSING = 3  # of 4
CHECKS_NEEDED_NON_CONDENSING = 2  # of 3: condensing is no check
# The diagnosis is firm from this many heating days in its window, provisional before: in the
# government's blind trial of heat-loss meters the 7-day method scattered ±33 % (CVRMSE 24 %),
# the 21-day ones 15–28 % (TEST, 2022, p. 92); IEA EBC Annex 71 asks about 3 weeks.
FIRM_HEATING_DAYS = 21
# "Good condensing" by fuel: the share of heating burn time below the fuel's condensing line,
# about 6 points under what outdoor-reset control reached in Butcher's study (BNL 2004: 96 % of
# the season's load condensing on gas, 90 % on propane, 80 % on oil; SWA 2012: over 96 % when
# optimised). A fuel not said is judged as gas.
GOOD_CONDENSING_GAS = 0.9
_GOOD_CONDENSING = {"lpg": 0.85, "oil": 0.75}
# The boiler's lowest output from which it is too large for mild days: half the design load, a
# plant size ratio above 3 at a 1:6 turndown, where oversizing costs 6–9 % (Bennett and Elwell
# 2020).
LARGE_MIN_POWER = 0.5


def good_condensing_for(heat_source: object) -> float:
    """The "good condensing" share for the boiler's heat source (its value, as the options store
    it): LPG's or fuel oil's, else natural gas's — also where the fuel is not said."""
    return _GOOD_CONDENSING.get(str(heat_source), GOOD_CONDENSING_GAS)


class Diagnosis(StrEnum):
    FINE = "fine"  # no problem found, enough checks made
    WORTH_A_LOOK = "worth_a_look"  # a problem found
    NOT_ENOUGH_DATA = "not_enough_data"


class ReasonCode(StrEnum):
    MONITORED_DAYS = "monitored_days"
    HEATING_BURNS = "heating_burns"
    NO_BURNER_SIGNAL = "no_burner_signal"  # S-43: no flame mapped, so no burns to judge
    CHECKS_MADE = "checks_made"  # S-32: too few checks made to call the boiler fine
    FREQUENT_STARTS = "frequent_starts"
    SOME_STARTS = "some_starts"  # between few and frequent
    FEW_STARTS = "few_starts"
    START_LOSS_HIGH = "start_loss_high"  # the fuel lost to starting and stopping
    START_LOSS_LOW = "start_loss_low"
    LOW_CONDENSING = "low_condensing"
    SOME_CONDENSING = "some_condensing"  # between "low" and the fuel's "good"
    GOOD_CONDENSING = "good_condensing"
    CONDENSING_UNKNOWN = "condensing_unknown"
    LOAD_OFTEN_BELOW_MIN_POWER = "load_often_below_min_power"  # information
    LOAD_BELOW_MIN_FAST_CYCLES = "load_below_min_fast_cycles"  # ... and the boiler cycles fast
    LOAD_BELOW_MIN_LARGE_BOILER = "load_below_min_large_boiler"  # ... its minimum half the load
    # I20.2: often below, but the last days' breaks lead elsewhere — the rooms' control, the
    # water warmer than the rooms need, the water too cold for the rooms short — or nowhere.
    LOAD_BELOW_MIN_ROOM_CONTROL = "load_below_min_room_control"
    LOAD_BELOW_MIN_WARM_WATER = "load_below_min_warm_water"
    LOAD_BELOW_MIN_COLD_WATER = "load_below_min_cold_water"
    # W32: the same two in a house with more than one water, of the main curve's.
    LOAD_BELOW_MIN_WARM_WATER_MAIN_CURVE = "load_below_min_warm_water_main_curve"
    LOAD_BELOW_MIN_COLD_WATER_MAIN_CURVE = "load_below_min_cold_water_main_curve"
    LOAD_BELOW_MIN_CAUSE_UNKNOWN = "load_below_min_cause_unknown"
    LOAD_SOMETIMES_BELOW_MIN_POWER = "load_sometimes_below_min_power"  # between rarely and often
    LOAD_RARELY_BELOW_MIN_POWER = "load_rarely_below_min_power"
    LOAD_UNKNOWN = "load_unknown"


class StartsMethod(StrEnum):
    """I22.10: how the starts — with the start loss, the condensing share and the mean return —
    were judged."""

    PLAIN = "plain"  # as measured over the window: one of its days kept no bands
    SEASON = "season"  # weighed by outdoor band to the reference season (``core.season``)


class ProvisionalCause(StrEnum):
    """I22.10: why a diagnosis is provisional — the first that applies, in this order."""

    TOO_FEW_DAYS = "too_few_days"  # fewer than ``FIRM_HEATING_DAYS`` with heating, or not counted
    DAYS_WITHOUT_BANDS = "days_without_bands"  # a day of the window kept no bands: no season
    SEASON_NOT_SEEN = "season_not_seen"  # less than ``FIRM_SEASON_SEEN`` of the season seen


class LoadMissing(StrEnum):
    """Why the load was not judged against the boiler's lowest output: the one input to see to
    first — what the user can set before what the plugin measures itself over the heating days
    (``LoadBasis.missing``). Nothing of the house is entered (I14.11)."""

    MIN_POWER = "min_power_missing"  # the boiler's lowest output, a setting
    OUTDOOR = "outdoor_missing"  # under a day of outdoor temperature in heating weather
    HEAT = "heat_not_known"  # no modulation or highest output: the house cannot be measured
    HOUSE = "house_not_measured"  # the heat loss and the heating threshold
    HEAT_LOSS = "heat_loss_not_measured"
    HEATING_THRESHOLD = "heating_threshold_not_measured"


class ReasonKind(StrEnum):
    PROBLEM = "problem"  # a problem found: the boiler is worth a look
    INFO = "info"  # a finding to know, not a problem
    FINE = "fine"  # nothing to look at here
    MISSING = "missing"  # could not be checked
    DATA = "data"  # why there is not enough data yet


@dataclass(frozen=True, slots=True)
class Reason:
    code: ReasonCode
    kind: ReasonKind
    value: float | None = None
    # The limit the value is judged against; for a value between two limits, the lower one.
    limit: float | None = None
    # For a value between two limits, the upper one.
    upper: float | None = None
    # Where a code says more: what the load check lacks.
    detail: LoadMissing | None = None
    # I13.5: beside the start loss, the share of burns under 3 minutes, where known.
    very_short_share: float | None = None
    # Beside the start loss, the share of burns under the short burn (10 minutes).
    short_share: float | None = None
    # Beside the condensing share, the mean return during heating burns (°C).
    mean_return: float | None = None
    # Beside the condensing share, the return below which the boiler condenses (°C).
    condensing_return: float | None = None
    # Beside the load: the boiler's lowest output against the house's design load; the outdoor
    # temperature above which the house needs less than that output (°C), and the output (kW),
    # where known; and the heating burn time a start, on average (s).
    min_to_design: float | None = None
    crossover: float | None = None
    min_power_kw: float | None = None
    mean_burn_s: float | None = None
    # I20.2: beside the load, the days its share is taken over (the season kept) and the days
    # the mean burn covers (the diagnosis's window).
    season_days: int | None = None
    window_days: int | None = None
    # I16.4: beside the starts, the window's starts by trigger, where its days kept them; and
    # where they are frequent or in between, their likely cause.
    triggers: StartSplit | None = None
    cause: Cause | None = None
    # I22.12: the days the mean return covers (those that kept its integral) and the days the
    # starts by trigger cover (those that kept the split), each where its figure is known.
    mean_return_days: int | None = None
    triggers_days: int | None = None


@dataclass(frozen=True, slots=True)
class DiagnosisOptions:
    min_days: float = 7.0
    min_heating_burns: int = 20
    # Starts per heating hour (ASHRAE 103: a thermostat-cycled boiler starts 1.3–1.4 times an
    # hour over a season, at most 2 — DOE 1997, NISTIR 6913): few up to 1.5, frequent above
    # 3, 1.5 times the test's maximum and about the UK field's median (Bennett et al. 2019).
    frequent_starts_per_hour: float = 3.0
    few_starts_per_hour: float = 1.5
    # The fuel lost to starts that is a problem: 1 %, about what a controls upgrade gains (CEE
    # 2018 p. 8: 1.9 %; the ErP control classes 1–4 %, BRE 2017 p. 26) — the plugin's choice
    # from them; a mean burn of about 5 min at full rate reaches it.
    start_loss_limit: float = 0.01
    # Low condensing below half the burn time: the return should be below the dew point "for the
    # majority of the year" (BEIS 2022 p. 15).
    low_condensing_share: float = 0.5
    good_condensing_share: float = GOOD_CONDENSING_GAS
    # The load below the minimum from 30 % of heating time: over a reference season, a minimum
    # of about 0.3 times the design load, where the sources put the onset of a problem (Ecodesign
    # Reg. 811/2013 and 813/2013, derived). Information unless the boiler cycles fast or its
    # minimum is ``large_min_power`` of the design load or more.
    below_min_power_share: float = 0.3
    rarely_below_min_power_share: float = 0.1
    large_min_power: float = LARGE_MIN_POWER
    # A boiler not built to condense runs its return hot on purpose: condensing is no check.
    condensing_boiler: bool = True


@dataclass(frozen=True, slots=True)
class Sizing:
    """I13.4: the boiler's lowest and highest output against the house's design load — the
    heat loss at the design outdoor temperature, ``H · (indoor − design outdoor)``, as the
    user's own heat-load calculation gives it — each where known; and the share of the design
    load from which the lowest output is too large for mild days."""

    min_power_kw: float | None
    max_power_kw: float | None
    design_load_kw: float | None
    design_outdoor: float | None  # °C, where the design load is reckoned
    large_from: float = LARGE_MIN_POWER

    @property
    def min_to_design(self) -> float | None:
        """The boiler's lowest output as a share of the design load, where both are known."""
        if self.min_power_kw is None or self.design_load_kw is None or self.design_load_kw <= 0:
            return None
        return self.min_power_kw / self.design_load_kw

    @property
    def too_large(self) -> bool | None:
        """Whether the lowest output is ``large_from`` of the design load or more; ``None``
        where either is not known."""
        ratio = self.min_to_design
        return None if ratio is None else ratio >= self.large_from

    @classmethod
    def from_parameters(
        cls, parameters: ParameterSet, large_from: float = LARGE_MIN_POWER
    ) -> Sizing | None:
        """The powers in use (entered or confirmed), and the design load from a trusted heat
        loss — entered, or measured with confidence (S-17) — at the design outdoor and indoor
        temperatures in use; ``None`` where none of them is known."""
        loss = parameters.get(ParameterKey.LOSS_COEFFICIENT).effective()
        outdoor = parameters.value(ParameterKey.DESIGN_OUTDOOR)
        indoor = parameters.value(ParameterKey.INDOOR_REFERENCE)
        load = (
            loss.value * (indoor - outdoor)
            if loss is not None and trusted(loss) and outdoor is not None and indoor is not None
            else None
        )
        found = cls(
            parameters.value(ParameterKey.BOILER_MIN_POWER),
            parameters.value(ParameterKey.BOILER_MAX_POWER),
            load,
            None if load is None else outdoor,
            large_from,
        )
        if found.min_power_kw is None and found.max_power_kw is None and load is None:
            return None
        return found


@dataclass(frozen=True, slots=True)
class DiagnosisResult:
    diagnosis: Diagnosis
    reasons: tuple[Reason, ...] = field(default_factory=tuple)
    # P-96, I15.3: the days of the window the plugin controlled the boiler an hour or more in —
    # counted, not left out: the diagnosis is the boiler's state now, with or without control.
    days_under_control: int = 0
    # I13.4: the boiler's outputs against the house's design load, shown beside the reasons.
    sizing: Sizing | None = None
    # A diagnosis on fewer than ``FIRM_HEATING_DAYS`` heating days, or on days not counted, or
    # one that has seen less than ``FIRM_SEASON_SEEN`` of its reference season, or none.
    provisional: bool = False
    heating_days: int | None = None  # the days with heating in the diagnosis's window
    # The share of the reference season's weight the window held no heating in, and which
    # season that is; ``None`` where the days kept no bands.
    season_unseen: float | None = None
    season_reference: SeasonReference | None = None
    # Decision 13: only heating burns count; without a hot-water or heating signal, for a boiler
    # that heats hot water, which burns were hot water is a guess.
    burn_split_guessed: bool = False
    # I20.2: the breaks of the history kept by cause and outdoor band, where looked at.
    breaks: BreakBands | None = None
    # I22.10: how the starts were judged (``None`` without a flame signal), and why the
    # diagnosis is provisional (``None`` where it is not).
    starts_method: StartsMethod | None = None
    provisional_cause: ProvisionalCause | None = None
    # I22.14: the end of each kept day with data, oldest first — today's left out.
    kept_day_ends: tuple[float, ...] = ()

    def days_read_back(self, monitoring_since: float | None) -> int | None:
        """I22.14: the kept days that ended by ``monitoring_since`` — read back from the
        recorder before monitoring began; a day under way then counts as monitored. ``None``
        without that moment."""
        if monitoring_since is None or not math.isfinite(monitoring_since):
            return None
        return sum(1 for end in self.kept_day_ends if end <= monitoring_since)


def load_below_min_share(
    outdoor: Series[float], model: LoadModel, min_power_kw: float, start: float, end: float
) -> Share:
    """Share of heating-season time (outdoor below the threshold) with the load below the
    boiler's minimum power."""
    crossover = model.outdoor_at_load(min_power_kw)
    season = 0.0
    below = 0.0
    for segment in outdoor.segments(start, end):
        if segment.value is None or segment.value >= model.heating_threshold:
            continue
        season += segment.duration
        if segment.value > crossover:
            below += segment.duration
    return Share(below / season if season > 0 else None, season)


@dataclass(frozen=True, slots=True)
class LoadBasis:
    """What the load check rests on (S-17): the building model when it is trusted — both
    values entered, or measured or learned with confidence — and the boiler's minimum power.
    ``loss_known`` and ``threshold_known``: which of the model's two values is trusted;
    ``heat_known``: whether the boiler's heat can be told from its modulation and outputs, as
    measuring the house needs. ``min_to_design``: the boiler's lowest output against the house's
    design load, where both are known."""

    model: LoadModel | None = None
    min_power_kw: float | None = None
    min_to_design: float | None = None
    loss_known: bool = False
    threshold_known: bool = False
    heat_known: bool = True

    @property
    def crossover(self) -> float | None:
        """The outdoor temperature above which the house needs less than the boiler's lowest
        output, where the model and that output are known."""
        if self.model is None or self.min_power_kw is None:
            return None
        return self.model.outdoor_at_load(self.min_power_kw)

    def missing(self, outdoor_known: bool) -> LoadMissing | None:
        """What the load check lacks, ``outdoor_known``: whether any outdoor temperature is;
        ``None`` where it lacks nothing of these."""
        if self.min_power_kw is None:
            return LoadMissing.MIN_POWER
        if not outdoor_known:
            return LoadMissing.OUTDOOR
        if self.model is not None:
            return None
        if not self.heat_known:
            return LoadMissing.HEAT
        if self.loss_known:
            return LoadMissing.HEATING_THRESHOLD
        return LoadMissing.HEAT_LOSS if self.threshold_known else LoadMissing.HOUSE

    @classmethod
    def from_parameters(cls, parameters: ParameterSet, *, modulation: bool = True) -> LoadBasis:
        """``modulation``: whether the burner's modulation is mapped."""
        sizing = Sizing.from_parameters(parameters)
        min_power = parameters.value(ParameterKey.BOILER_MIN_POWER)
        max_power = parameters.value(ParameterKey.BOILER_MAX_POWER)
        return cls(
            trusted_load_model(parameters),
            min_power,
            None if sizing is None else sizing.min_to_design,
            trusted(parameters.get(ParameterKey.LOSS_COEFFICIENT).effective()),
            trusted(parameters.get(ParameterKey.HEATING_THRESHOLD).effective()),
            modulation and min_power is not None and max_power is not None,
        )


def assess(
    monitored_s: float,
    heating: CycleStats,
    condensing: Share | None,
    load_below_min: Share | None,
    options: DiagnosisOptions | None = None,
    *,
    load_missing: LoadMissing | None = None,
    burner_signal: bool = True,
    mean_return: float | None = None,
    min_to_design: float | None = None,
    heating_days: int | None = None,
    season: Season | None = None,
    condensing_return: float = DEFAULT_CONDENSING_RETURN,
    crossover: float | None = None,
    min_power_kw: float | None = None,
    start_split: StartSplit | None = None,
    breaks: BreakBands | None = None,
    season_days: int | None = None,
    window_days: int | None = None,
    mean_return_days: int | None = None,
    triggers_days: int | None = None,
) -> DiagnosisResult:
    """The diagnosis from the monitoring period's metrics.

    ``heating`` holds the heating-burn statistics of the period; ``condensing`` is ``None`` when
    the return is not mapped, ``mean_return`` the return's mean over the same burn time, and
    ``condensing_return`` the return below which the boiler condenses; ``load_below_min`` is
    ``None`` without a trusted load model, a minimum power or outdoor data —
    ``load_missing`` which of them is to be seen to first (S-17) — ``min_to_design``
    the boiler's lowest output against the design load, ``crossover`` the outdoor temperature
    above which the house needs less than that output and ``min_power_kw`` the output, where
    known. ``burner_signal``: whether a flame signal is mapped at all (S-43). ``heating_days``:
    the days with heating the period holds; a diagnosis is provisional on fewer than
    ``FIRM_HEATING_DAYS``, or where they are not counted. ``season``: the weather's checks
    weighed to the reference season — the starts, the start loss, the condensing share and the
    mean return judged from it, the data's sufficiency still from ``heating``; a diagnosis
    without it, or that has seen less than ``FIRM_SEASON_SEEN`` of the season, is provisional.
    ``breaks``: the breaks of the history kept by cause (I20.2) — a load often below the lowest
    output names what leads; ``None``: not looked at, the load judged as before.
    ``season_days`` and ``window_days``: the days the load share and the mean burn cover;
    ``mean_return_days`` and ``triggers_days`` the days the mean return and ``start_split`` cover
    (I22.12). The result says which method the starts were judged by and why it is provisional
    (I22.10).
    """
    opts = options or DiagnosisOptions()
    unseen = None if season is None else season.unseen
    reference = None if season is None else season.reference
    method = StartsMethod.PLAIN if season is None else StartsMethod.SEASON
    if not burner_signal:
        return DiagnosisResult(
            Diagnosis.NOT_ENOUGH_DATA, (Reason(ReasonCode.NO_BURNER_SIGNAL, ReasonKind.DATA),)
        )
    days = monitored_s / DAY
    if days < opts.min_days * MIN_COVERAGE or heating.complete_burns < opts.min_heating_burns:
        return DiagnosisResult(
            Diagnosis.NOT_ENOUGH_DATA,
            (
                Reason(ReasonCode.MONITORED_DAYS, ReasonKind.DATA, days, opts.min_days),
                Reason(
                    ReasonCode.HEATING_BURNS,
                    ReasonKind.DATA,
                    heating.complete_burns,
                    opts.min_heating_burns,
                ),
            ),
            heating_days=heating_days,
            season_unseen=unseen,
            season_reference=reference,
            starts_method=method,
        )

    if condensing is not None and condensing.basis_s < MIN_CONDENSING_BASIS_S:
        condensing = None  # minutes of a known return decide nothing
    if load_below_min is not None and load_below_min.basis_s < MIN_LOAD_BASIS_S:
        load_below_min = None
    starts_per_hour, loss = heating.starts_per_hour, heating.start_loss
    if season is not None:  # the weather's checks as over the reference season
        starts_per_hour, loss, mean_return = (
            season.starts_per_hour,
            season.start_loss,
            season.mean_return,
        )
        if condensing is not None:
            condensing = Share(season.condensing, condensing.basis_s)

    starts_made, starts = _starts_check(
        starts_per_hour,
        opts,
        start_split,
        _minimum_above_load(load_below_min, opts),
        triggers_days,
    )
    burns_made, burns = _burns_check(loss, heating, opts)
    # HEM-VAL-05: below the minimum the cost is large only where the boiler cycles fast — the
    # diagnosis's own start and burn figures say whether it does.
    fast = any(r.kind is ReasonKind.PROBLEM for r in (*starts, *burns))
    reasons: list[Reason] = [*starts, *burns]
    made = starts_made + burns_made  # S-32: checks with a known input, whatever found
    beside_load = _LoadFigures(
        min_to_design,
        crossover,
        min_power_kw,
        heating.burn_s / heating.starts if heating.starts > 0 else None,
        season_days,
        window_days,
    )
    for counted, found in (
        _condensing_check(condensing, opts, mean_return, condensing_return, mean_return_days),
        _load_check(load_below_min, opts, load_missing, beside_load, fast, breaks),
    ):
        made += counted
        reasons += found
    cause = _provisional_cause(heating_days, unseen)
    result = DiagnosisResult(
        Diagnosis.FINE,
        tuple(reasons),
        provisional=cause is not None,
        heating_days=heating_days,
        season_unseen=unseen,
        season_reference=reference,
        starts_method=method,
        provisional_cause=cause,
    )
    if any(r.kind is ReasonKind.PROBLEM for r in reasons):
        return replace(result, diagnosis=Diagnosis.WORTH_A_LOOK)
    needed = CHECKS_NEEDED_CONDENSING if opts.condensing_boiler else CHECKS_NEEDED_NON_CONDENSING
    if made < needed:
        counted_reason = Reason(ReasonCode.CHECKS_MADE, ReasonKind.DATA, made, needed)
        return replace(
            result,
            diagnosis=Diagnosis.NOT_ENOUGH_DATA,
            reasons=(counted_reason, *reasons),
            provisional=False,
            provisional_cause=None,
        )
    return result


def _provisional_cause(heating_days: int | None, unseen: float | None) -> ProvisionalCause | None:
    """I22.10: why a diagnosis is provisional, the first that applies — fewer than
    ``FIRM_HEATING_DAYS`` with heating (or not counted), no season (a day of the window without
    bands), less than ``FIRM_SEASON_SEEN`` of the season seen; ``None``: it is firm."""
    if heating_days is None or heating_days < FIRM_HEATING_DAYS:
        return ProvisionalCause.TOO_FEW_DAYS
    if unseen is None:
        return ProvisionalCause.DAYS_WITHOUT_BANDS
    if 1.0 - unseen < FIRM_SEASON_SEEN:
        return ProvisionalCause.SEASON_NOT_SEEN
    return None


def _starts_check(
    starts: float | None,
    opts: DiagnosisOptions,
    split: StartSplit | None = None,
    minimum_above_load: bool | None = None,
    split_days: int | None = None,
) -> tuple[int, list[Reason]]:
    """Heating starts per hour: checked when known; frequent is a problem, few is fine, in
    between information with both limits. Each with the starts by trigger (``split``) and the
    days they cover (I22.12), and beside frequent or in-between starts their likely cause
    (I16.4)."""
    if starts is None:
        return 0, []
    cause = None if split is None else starts_cause(split, minimum_above_load)
    split_days = None if split is None else split_days
    if starts > opts.frequent_starts_per_hour:
        problem = Reason(
            ReasonCode.FREQUENT_STARTS,
            ReasonKind.PROBLEM,
            starts,
            opts.frequent_starts_per_hour,
            triggers=split,
            cause=cause,
            triggers_days=split_days,
        )
        return 1, [problem]
    if starts <= opts.few_starts_per_hour:
        fine = Reason(
            ReasonCode.FEW_STARTS,
            ReasonKind.FINE,
            starts,
            opts.few_starts_per_hour,
            triggers=split,
            triggers_days=split_days,
        )
        return 1, [fine]
    between = Reason(
        ReasonCode.SOME_STARTS,
        ReasonKind.INFO,
        starts,
        opts.few_starts_per_hour,
        upper=opts.frequent_starts_per_hour,
        triggers=split,
        cause=cause,
        triggers_days=split_days,
    )
    return 1, [between]


def _minimum_above_load(load_below_min: Share | None, opts: DiagnosisOptions) -> bool | None:
    """Whether the boiler's lowest output stands above the house's load, from the load share:
    often below it, yes; rarely, no; in between or unknown, not told."""
    if load_below_min is None or load_below_min.value is None:
        return None
    if load_below_min.value >= opts.below_min_power_share:
        return True
    if load_below_min.value < opts.rarely_below_min_power_share:
        return False
    return None


def _burns_check(
    loss: float | None, heating: CycleStats, opts: DiagnosisOptions
) -> tuple[int, list[Reason]]:
    """The fuel lost to starting and stopping (``CycleStats.start_loss``, or as over the season):
    checked when known; from its limit on a problem, else fine — the shares under 10 and under 3
    minutes shown beside it (I13.5)."""
    if loss is None:
        return 0, []
    high = loss >= opts.start_loss_limit
    found = Reason(
        ReasonCode.START_LOSS_HIGH if high else ReasonCode.START_LOSS_LOW,
        ReasonKind.PROBLEM if high else ReasonKind.FINE,
        loss,
        opts.start_loss_limit,
        very_short_share=heating.very_short_burn_share,
        short_share=heating.short_burn_share,
    )
    return 1, [found]


def _condensing_check(
    condensing: Share | None,
    opts: DiagnosisOptions,
    mean_return: float | None,
    condensing_return: float,
    mean_return_days: int | None = None,
) -> tuple[int, list[Reason]]:
    """The condensing share, for a boiler built to condense only: unknown is named; low is a
    problem; from the fuel's "good" share on it is fine, in between information with both
    limits — the mean return, with the days it covers (I22.12), and the condensing return
    beside each."""
    if not opts.condensing_boiler:  # a boiler not built to condense is not judged on it
        return 0, []
    if condensing is None or condensing.value is None:
        return 0, [Reason(ReasonCode.CONDENSING_UNKNOWN, ReasonKind.MISSING)]
    value = condensing.value
    upper: float | None = None
    if value < opts.low_condensing_share:
        code, kind, limit = (
            ReasonCode.LOW_CONDENSING,
            ReasonKind.PROBLEM,
            opts.low_condensing_share,
        )
    elif value >= opts.good_condensing_share:
        code, kind, limit = ReasonCode.GOOD_CONDENSING, ReasonKind.FINE, opts.good_condensing_share
    else:
        code, kind, limit = ReasonCode.SOME_CONDENSING, ReasonKind.INFO, opts.low_condensing_share
        upper = opts.good_condensing_share
    found = Reason(
        code,
        kind,
        value,
        limit,
        upper=upper,
        mean_return=mean_return,
        condensing_return=condensing_return,
        mean_return_days=None if mean_return is None else mean_return_days,
    )
    return 1, [found]


@dataclass(frozen=True, slots=True)
class _LoadFigures:
    """The figures beside a load reason, each where known."""

    min_to_design: float | None
    crossover: float | None
    min_power_kw: float | None
    mean_burn_s: float | None
    season_days: int | None = None
    window_days: int | None = None


def _load_check(
    load_below_min: Share | None,
    opts: DiagnosisOptions,
    missing: LoadMissing | None,
    figures: _LoadFigures,
    fast_cycles: bool = False,
    breaks: BreakBands | None = None,
) -> tuple[int, list[Reason]]:
    """The share of heating time with the load below the boiler's minimum power: unknown is
    named with what it lacks (S-17) — nothing of the house or the boiler: too little outdoor
    temperature known; often below is information — the boiler must
    then switch on and off — and a problem where the boiler's minimum is ``large_min_power`` of
    the design load or more, or the boiler cycles fast; rarely is fine, in between information
    with both limits. The figures beside each. I20.2: often below, with ``breaks`` looked at,
    "mild days" only where the boiler cycling above the crossover leads; the rooms' control
    leading is information; the water warmer than the rooms need, or too cold, as fast cycles;
    none leading, information."""
    if load_below_min is None or load_below_min.value is None:
        lacks = missing or LoadMissing.OUTDOOR
        return 0, [Reason(ReasonCode.LOAD_UNKNOWN, ReasonKind.MISSING, detail=lacks)]
    value = load_below_min.value
    upper: float | None = None
    limit = opts.below_min_power_share
    if value >= opts.below_min_power_share:
        ratio = figures.min_to_design
        if ratio is not None and ratio >= opts.large_min_power:
            code, kind = ReasonCode.LOAD_BELOW_MIN_LARGE_BOILER, ReasonKind.PROBLEM
        else:
            code, kind = _often(fast_cycles, breaks)
    elif value < opts.rarely_below_min_power_share:
        code, kind = ReasonCode.LOAD_RARELY_BELOW_MIN_POWER, ReasonKind.FINE
        limit = opts.rarely_below_min_power_share
    else:
        code, kind = ReasonCode.LOAD_SOMETIMES_BELOW_MIN_POWER, ReasonKind.INFO
        limit, upper = opts.rarely_below_min_power_share, opts.below_min_power_share
    found = Reason(
        code,
        kind,
        value,
        limit,
        upper=upper,
        min_to_design=figures.min_to_design,
        crossover=figures.crossover,
        min_power_kw=figures.min_power_kw,
        mean_burn_s=figures.mean_burn_s,
        season_days=figures.season_days,
        window_days=figures.window_days,
    )
    return 1, [found]


def _often(fast_cycles: bool, breaks: BreakBands | None) -> tuple[ReasonCode, ReasonKind]:
    """A load often below the lowest output, its boiler not too large: as the breaks lead
    (I20.2). Fast cycles are the load's problem where the boiler's own cycling leads — above the
    crossover, mild days; at or below it, the water warmer than the rooms need; a room short,
    the water too cold — never where the rooms' control does: the starts say that themselves."""
    lead = Lead.MILD_DAYS if breaks is None else breaks.lead
    problem = ReasonKind.PROBLEM if fast_cycles else ReasonKind.INFO
    if lead is Lead.MILD_DAYS:
        if fast_cycles:
            return ReasonCode.LOAD_BELOW_MIN_FAST_CYCLES, ReasonKind.PROBLEM
        return ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER, ReasonKind.INFO
    if lead is Lead.WARM_WATER:
        return ReasonCode.LOAD_BELOW_MIN_WARM_WATER, problem
    if lead is Lead.COLD_WATER:
        return ReasonCode.LOAD_BELOW_MIN_COLD_WATER, problem
    if lead is Lead.WARM_WATER_MAIN_CURVE:
        return ReasonCode.LOAD_BELOW_MIN_WARM_WATER_MAIN_CURVE, problem
    if lead is Lead.COLD_WATER_MAIN_CURVE:
        return ReasonCode.LOAD_BELOW_MIN_COLD_WATER_MAIN_CURVE, problem
    if lead is Lead.ROOMS:
        return ReasonCode.LOAD_BELOW_MIN_ROOM_CONTROL, ReasonKind.INFO
    return ReasonCode.LOAD_BELOW_MIN_CAUSE_UNKNOWN, ReasonKind.INFO
