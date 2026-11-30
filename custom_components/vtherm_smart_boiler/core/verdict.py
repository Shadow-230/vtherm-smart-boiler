"""Verdict: is boiler control worth enabling here? Always with reasons.

Too little data gives "not enough data". Every finding — frequent starts, fuel lost to short
burns, little condensing, a building load often below the boiler's minimum power — is a reason,
and a problem says whether 0.2.2's control changes it (S-22). Control changes mainly condensing,
and only where it sets the water temperature, not through a relay; it can also add starts where
the house needs less than the boiler's lowest output (BRE 2017 p. 10; the Salford test; Beizaee
et al. 2015), so it improves none of the other problems. "Worth it" comes only from a problem
control changes (the user's answer K, 2026-09-27); the others are shown as "not changed".
"Not worth it" needs enough criteria judged — 3 of 4, 2 of 3 for a boiler not built to condense
(S-32) — otherwise it is "not enough data" too. The load criterion counts only with a trusted
building model (S-17), and without a burner signal there is no verdict (S-43). Every reason
carries its value and limit so the user sees why. Beside the reasons, the boiler's lowest and
highest output and the house's design load (``Sizing``, I13.4).

The owner's decision of 2026-11-30 ("we update according to the publications",
``research/2026-11-30-verdict-literature.md`` and ``research/2026-11-30-deep-monitor-values.md``):
short burns are judged by the fuel their starts cost (the EST/GASTEC trial's model), not by their
share; a load often below the boiler's minimum is information, a problem only where the minimum
is half the design load or more (Bennett and Elwell 2020) or the boiler cycles fast (HEM-VAL-05);
"good condensing" is set by the fuel (Butcher 2004), the mean return shown beside it (SAP 10.2);
a verdict on fewer than 21 heating days is provisional (the TEST trial of heat-loss meters). The
criteria that depend on the weather are weighed to a reference season by outdoor band
(``core.season``), and a verdict that has not seen enough of that season is provisional too.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import StrEnum

from .building import LoadModel, trusted, trusted_load_model
from .metrics import CycleStats, Share
from .parameters import ParameterKey, ParameterSet
from .season import FIRM_SEASON_SEEN, Season, SeasonReference
from .series import Series

DAY = 86400.0
# Share of the monitoring days that must hold known data: a restart's seconds of unknown state
# must not keep the verdict away for ever.
MIN_COVERAGE = 0.9
# The least a share must rest on to decide anything, as the burn statistics need 20 burns.
MIN_CONDENSING_BASIS_S = 10 * 3600.0  # heating burn time with the return known
MIN_LOAD_BASIS_S = 86400.0  # heating-season time with the load known
# S-32: the criteria judged — starts, burn length, condensing, load — "not worth it" needs: all
# but one. The plugin's own choice (provisional, K4): no publication sets a rule for how many
# criteria a verdict needs (searched: ASHRAE Guideline 14, IPMVP, the TEST trial, the SMETER
# guide, CEE 2016, IEA EBC Annex 71; research/2026-11-30-deep-monitor-values.md §8).
CRITERIA_JUDGED_CONDENSING = 3  # of 4
CRITERIA_JUDGED_NON_CONDENSING = 2  # of 3: condensing is no criterion
# The verdict is firm from this many heating days in its window, provisional before: in the
# government's blind trial of heat-loss meters the 7-day method scattered ±33 % (CVRMSE 24 %),
# the 21-day ones 15–28 % (TEST, 2022, p. 92); IEA EBC Annex 71 asks about 3 weeks.
FIRM_HEATING_DAYS = 21
# S-17: the load was not judged because the building model is only an estimate.
ESTIMATE_ONLY = "estimate_only"
# Y4: low condensing is not changed because control does not set the water temperature here —
# a relay, or no water-temperature control — not because of anything planned later.
WATER_NOT_CONTROLLED = "water_not_controlled"
# "Good condensing" by fuel: the share of heating burn time below the fuel's condensing line,
# about 6 points under what outdoor-reset control reached in Butcher's study (BNL 2004: 96 % of
# the season's load condensing on gas, 90 % on propane, 80 % on oil; SWA 2012: over 96 % when
# optimised). A fuel not said is judged as gas.
GOOD_CONDENSING_GAS = 0.9
_GOOD_CONDENSING = {"lpg": 0.85, "oil": 0.75}


def good_condensing_for(heat_source: object) -> float:
    """The "good condensing" share for the boiler's heat source (its value, as the options store
    it): LPG's or fuel oil's, else natural gas's — also where the fuel is not said."""
    return _GOOD_CONDENSING.get(str(heat_source), GOOD_CONDENSING_GAS)


class Verdict(StrEnum):
    WORTH_IT = "worth_it"
    NOT_WORTH_IT = "not_worth_it"
    NOT_ENOUGH_DATA = "not_enough_data"


class ReasonCode(StrEnum):
    MONITORED_DAYS = "monitored_days"
    HEATING_BURNS = "heating_burns"
    NO_BURNER_SIGNAL = "no_burner_signal"  # S-43: no flame mapped, so no burns to judge
    CRITERIA_JUDGED = "criteria_judged"  # S-32: too few criteria judged for "not worth it"
    FREQUENT_STARTS = "frequent_starts"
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
    LOAD_RARELY_BELOW_MIN_POWER = "load_rarely_below_min_power"
    LOAD_UNKNOWN = "load_unknown"


class ReasonKind(StrEnum):
    PROBLEM = "problem"  # a problem found; ``changed_by_control`` says whether control changes it
    INFO = "info"  # a finding to know, not a problem
    FINE = "fine"  # nothing to improve here
    MISSING = "missing"  # could not be judged
    DATA = "data"  # why there is not enough data yet


@dataclass(frozen=True, slots=True)
class Reason:
    code: ReasonCode
    kind: ReasonKind
    value: float | None = None
    limit: float | None = None
    # S-22: for a problem, whether 0.2.2's control changes it; ``None`` for any other reason.
    changed_by_control: bool | None = None
    # Where a code says more: why a criterion was not judged (``ESTIMATE_ONLY``), or why a
    # problem is not changed (``WATER_NOT_CONTROLLED``).
    detail: str | None = None
    # I13.5: beside the start loss, the share of burns under 3 minutes, where known.
    very_short_share: float | None = None
    # Beside the start loss, the share of burns under the short burn (10 minutes).
    short_share: float | None = None
    # Beside the condensing share, the mean return during heating burns (°C).
    mean_return: float | None = None
    # Beside the load, the boiler's lowest output against the house's design load.
    min_to_design: float | None = None


@dataclass(frozen=True, slots=True)
class VerdictOptions:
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
    # minimum is ``large_min_power`` of the design load or more: 0.5, a plant size ratio above 3
    # at a 1:6 turndown, where oversizing costs 6–9 % (Bennett and Elwell 2020).
    below_min_power_share: float = 0.3
    rarely_below_min_power_share: float = 0.1
    large_min_power: float = 0.5
    # A boiler not built to condense runs its return hot on purpose: condensing is no reason.
    condensing_boiler: bool = True
    # S-22: 0.2.2's control sets the water temperature here (a flow-setpoint boiler), so low
    # condensing is a problem it changes; not through a relay, nor where control is not offered.
    # Unknown, nothing is claimed changed.
    control_sets_water: bool = False


@dataclass(frozen=True, slots=True)
class Sizing:
    """I13.4: the boiler's lowest and highest output against the house's design load — the
    heat loss at the design outdoor temperature, ``H · (indoor − design outdoor)``, as the
    user's own heat-load calculation gives it — each where known."""

    min_power_kw: float | None
    max_power_kw: float | None
    design_load_kw: float | None
    design_outdoor: float | None  # °C, where the design load is reckoned

    @property
    def min_to_design(self) -> float | None:
        """The boiler's lowest output as a share of the design load, where both are known."""
        if self.min_power_kw is None or self.design_load_kw is None or self.design_load_kw <= 0:
            return None
        return self.min_power_kw / self.design_load_kw

    @classmethod
    def from_parameters(cls, parameters: ParameterSet) -> Sizing | None:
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
        )
        if found.min_power_kw is None and found.max_power_kw is None and load is None:
            return None
        return found


@dataclass(frozen=True, slots=True)
class VerdictResult:
    verdict: Verdict
    reasons: tuple[Reason, ...] = field(default_factory=tuple)
    # P-96: days with data left out because the plugin controlled the boiler for an hour or
    # more of them — the verdict is the installation's own, without control.
    days_left_out: int = 0
    # I13.4: the boiler's outputs against the house's design load, shown beside the reasons.
    sizing: Sizing | None = None
    # A verdict on fewer than ``FIRM_HEATING_DAYS`` heating days, or on days not counted, or
    # one that has seen less than ``FIRM_SEASON_SEEN`` of its reference season, or none.
    provisional: bool = False
    heating_days: int | None = None  # the days with heating in the verdict's window
    # The share of the reference season's weight the window held no heating in, and which
    # season that is; ``None`` where the days kept no bands.
    season_unseen: float | None = None
    season_reference: SeasonReference | None = None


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
    """What the load criterion rests on (S-17): the building model when it is trusted — both
    values entered, or measured or learned with confidence — and the boiler's minimum power.
    ``estimate_only``: with a minimum power, a model exists but only from rule-of-thumb
    defaults or uncertain values; it decides nothing, and the verdict says so. ``min_to_design``:
    the boiler's lowest output against the house's design load, where both are known."""

    model: LoadModel | None = None
    min_power_kw: float | None = None
    estimate_only: bool = False
    min_to_design: float | None = None

    @classmethod
    def from_parameters(cls, parameters: ParameterSet) -> LoadBasis:
        model = trusted_load_model(parameters)
        min_power = parameters.value(ParameterKey.BOILER_MIN_POWER)
        estimate = (
            model is None
            and min_power is not None
            and LoadModel.from_parameters(parameters) is not None
        )
        sizing = Sizing.from_parameters(parameters)
        return cls(model, min_power, estimate, None if sizing is None else sizing.min_to_design)


def assess(
    monitored_s: float,
    heating: CycleStats,
    condensing: Share | None,
    load_below_min: Share | None,
    options: VerdictOptions | None = None,
    *,
    load_estimate_only: bool = False,
    burner_signal: bool = True,
    mean_return: float | None = None,
    min_to_design: float | None = None,
    heating_days: int | None = None,
    season: Season | None = None,
) -> VerdictResult:
    """The verdict from the monitoring period's metrics.

    ``heating`` holds the heating-burn statistics of the period; ``condensing`` is ``None`` when
    the return is not mapped, ``mean_return`` the return's mean over the same burn time;
    ``load_below_min`` is ``None`` without a trusted load model, a minimum power or outdoor
    data — ``load_estimate_only`` when only the model's trust was lacking (S-17) — and
    ``min_to_design`` the boiler's lowest output against the design load, where known.
    ``burner_signal``: whether a flame signal is mapped at all (S-43). ``heating_days``: the days
    with heating the period holds; a verdict is provisional on fewer than ``FIRM_HEATING_DAYS``,
    or where they are not counted. ``season``: the weather's criteria weighed to the reference
    season — the starts, the start loss, the condensing share and the mean return judged from
    it, the data's sufficiency still from ``heating``; a verdict without it, or that has seen
    less than ``FIRM_SEASON_SEEN`` of the season, is provisional.
    """
    opts = options or VerdictOptions()
    unseen = None if season is None else season.unseen
    reference = None if season is None else season.reference
    if not burner_signal:
        return VerdictResult(
            Verdict.NOT_ENOUGH_DATA, (Reason(ReasonCode.NO_BURNER_SIGNAL, ReasonKind.DATA),)
        )
    days = monitored_s / DAY
    if days < opts.min_days * MIN_COVERAGE or heating.complete_burns < opts.min_heating_burns:
        return VerdictResult(
            Verdict.NOT_ENOUGH_DATA,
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
        )

    if condensing is not None and condensing.basis_s < MIN_CONDENSING_BASIS_S:
        condensing = None  # minutes of a known return decide nothing
    if load_below_min is not None and load_below_min.basis_s < MIN_LOAD_BASIS_S:
        load_below_min = None
    starts_per_hour, loss = heating.starts_per_hour, heating.start_loss
    if season is not None:  # the weather's criteria as over the reference season
        starts_per_hour, loss, mean_return = (
            season.starts_per_hour,
            season.start_loss,
            season.mean_return,
        )
        if condensing is not None:
            condensing = Share(season.condensing, condensing.basis_s)

    starts_judged, starts = _starts_criterion(starts_per_hour, opts)
    burns_judged, burns = _burns_criterion(loss, heating, opts)
    # HEM-VAL-05: below the minimum the cost is large only where the boiler cycles fast — the
    # verdict's own start and burn figures say whether it does.
    fast = any(r.kind is ReasonKind.PROBLEM for r in (*starts, *burns))
    reasons: list[Reason] = [*starts, *burns]
    judged = starts_judged + burns_judged  # S-32: criteria with a known input, whatever found
    for counted, found in (
        _condensing_criterion(condensing, opts, mean_return),
        _load_criterion(load_below_min, opts, load_estimate_only, min_to_design, fast),
    ):
        judged += counted
        reasons += found
    provisional = (
        heating_days is None
        or heating_days < FIRM_HEATING_DAYS
        or unseen is None
        or 1.0 - unseen < FIRM_SEASON_SEEN
    )
    result = VerdictResult(
        Verdict.NOT_WORTH_IT,
        tuple(reasons),
        provisional=provisional,
        heating_days=heating_days,
        season_unseen=unseen,
        season_reference=reference,
    )
    # Answer K: "worth it" only from a problem control changes; the others stay as reasons.
    if any(r.kind is ReasonKind.PROBLEM and r.changed_by_control for r in reasons):
        return replace(result, verdict=Verdict.WORTH_IT)
    needed = (
        CRITERIA_JUDGED_CONDENSING if opts.condensing_boiler else CRITERIA_JUDGED_NON_CONDENSING
    )
    if judged < needed:
        counted_reason = Reason(ReasonCode.CRITERIA_JUDGED, ReasonKind.DATA, judged, needed)
        return replace(
            result,
            verdict=Verdict.NOT_ENOUGH_DATA,
            reasons=(counted_reason, *reasons),
            provisional=False,
        )
    return result


def _starts_criterion(starts: float | None, opts: VerdictOptions) -> tuple[int, list[Reason]]:
    """Heating starts per hour: judged when known; frequent is a problem control does not
    improve — it can add starts, never remove them (anti-cycling: 0.3 at the earliest, decision
    13) —, few is fine, in between neither."""
    if starts is None:
        return 0, []
    if starts > opts.frequent_starts_per_hour:
        problem = Reason(
            ReasonCode.FREQUENT_STARTS,
            ReasonKind.PROBLEM,
            starts,
            opts.frequent_starts_per_hour,
            changed_by_control=False,
        )
        return 1, [problem]
    if starts <= opts.few_starts_per_hour:
        return 1, [Reason(ReasonCode.FEW_STARTS, ReasonKind.FINE, starts, opts.few_starts_per_hour)]
    return 1, []


def _burns_criterion(
    loss: float | None, heating: CycleStats, opts: VerdictOptions
) -> tuple[int, list[Reason]]:
    """The fuel lost to starting and stopping (``CycleStats.start_loss``, or as over the season):
    judged when known; from its limit on a problem control does not improve, else fine — the
    shares under 10 and under 3 minutes shown beside it (I13.5)."""
    if loss is None:
        return 0, []
    high = loss >= opts.start_loss_limit
    found = Reason(
        ReasonCode.START_LOSS_HIGH if high else ReasonCode.START_LOSS_LOW,
        ReasonKind.PROBLEM if high else ReasonKind.FINE,
        loss,
        opts.start_loss_limit,
        changed_by_control=False if high else None,
        very_short_share=heating.very_short_burn_share,
        short_share=heating.short_burn_share,
    )
    return 1, [found]


def _condensing_criterion(
    condensing: Share | None, opts: VerdictOptions, mean_return: float | None = None
) -> tuple[int, list[Reason]]:
    """The condensing share, for a boiler built to condense only: unknown is named; low is a
    problem control changes only where it sets the water; from the fuel's "good" share on it
    is fine, in between information — the mean return beside each."""
    if not opts.condensing_boiler:  # a boiler not built to condense is not judged on it
        return 0, []
    if condensing is None or condensing.value is None:
        return 0, [Reason(ReasonCode.CONDENSING_UNKNOWN, ReasonKind.MISSING)]
    if condensing.value < opts.low_condensing_share:
        problem = Reason(
            ReasonCode.LOW_CONDENSING,
            ReasonKind.PROBLEM,
            condensing.value,
            opts.low_condensing_share,
            # Lower water from the curve: only where control sets the water.
            changed_by_control=opts.control_sets_water,
            detail=None if opts.control_sets_water else WATER_NOT_CONTROLLED,
            mean_return=mean_return,
        )
        return 1, [problem]
    good = condensing.value >= opts.good_condensing_share
    found = Reason(
        ReasonCode.GOOD_CONDENSING if good else ReasonCode.SOME_CONDENSING,
        ReasonKind.FINE if good else ReasonKind.INFO,
        condensing.value,
        opts.good_condensing_share,
        mean_return=mean_return,
    )
    return 1, [found]


def _load_criterion(
    load_below_min: Share | None,
    opts: VerdictOptions,
    estimate_only: bool,
    min_to_design: float | None = None,
    fast_cycles: bool = False,
) -> tuple[int, list[Reason]]:
    """The share of heating time with the load below the boiler's minimum power: unknown is
    named (a rule-of-thumb model saying so, S-17); often below is information — the boiler must
    then switch on and off — and a problem control does not improve where the boiler's minimum
    is ``large_min_power`` of the design load or more, or the boiler cycles fast; rarely is
    fine. The boiler's minimum against the design load beside each."""
    if load_below_min is None or load_below_min.value is None:
        missing = Reason(
            ReasonCode.LOAD_UNKNOWN,
            ReasonKind.MISSING,
            detail=ESTIMATE_ONLY if estimate_only else None,
        )
        return 0, [missing]
    value = load_below_min.value
    if value >= opts.below_min_power_share:
        large = min_to_design is not None and min_to_design >= opts.large_min_power
        if large or fast_cycles:
            code = (
                ReasonCode.LOAD_BELOW_MIN_LARGE_BOILER
                if large
                else ReasonCode.LOAD_BELOW_MIN_FAST_CYCLES
            )
            problem = Reason(
                code,
                ReasonKind.PROBLEM,
                value,
                opts.below_min_power_share,
                changed_by_control=False,
                min_to_design=min_to_design,
            )
            return 1, [problem]
        info = Reason(
            ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER,
            ReasonKind.INFO,
            value,
            opts.below_min_power_share,
            min_to_design=min_to_design,
        )
        return 1, [info]
    if value < opts.rarely_below_min_power_share:
        fine = Reason(
            ReasonCode.LOAD_RARELY_BELOW_MIN_POWER,
            ReasonKind.FINE,
            value,
            opts.rarely_below_min_power_share,
            min_to_design=min_to_design,
        )
        return 1, [fine]
    return 1, []
