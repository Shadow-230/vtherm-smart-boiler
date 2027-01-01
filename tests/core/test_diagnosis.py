"""The boiler diagnosis: enough data, problems and fine findings, load against the boiler's
minimum power — fine, worth a look or not enough data, never a word on control (I15.3)."""

from __future__ import annotations

from dataclasses import fields, replace

import pytest

from custom_components.vtherm_smart_boiler.core.building import LoadModel
from custom_components.vtherm_smart_boiler.core.diagnosis import (
    LARGE_MIN_POWER,
    Diagnosis,
    DiagnosisOptions,
    DiagnosisResult,
    LoadBasis,
    LoadMissing,
    ProvisionalCause,
    Reason,
    ReasonCode,
    ReasonKind,
    Sizing,
    StartsMethod,
    assess,
    load_below_min_share,
)
from custom_components.vtherm_smart_boiler.core.metrics import (
    DEFAULT_CONDENSING_RETURN,
    CycleStats,
    Share,
)
from custom_components.vtherm_smart_boiler.core.parameters import (
    Estimate,
    ParameterKey,
    ParameterSet,
    Source,
)
from custom_components.vtherm_smart_boiler.core.season import Season, SeasonReference
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.starts import Cause, StartSplit

OPTIONS = DiagnosisOptions()

DAY = 86400.0
HOUR = 3600.0


def stats(
    starts_per_hour: float, short_share: float, burns: int = 100, mean_burn_s: float | None = None
) -> CycleStats:
    """Ten days of heating burns; mostly short ones (over half) last 2 minutes on average, else
    20: their starts cost 2.3 % or 0.26 % of the fuel."""
    observed = 10 * DAY
    starts = round(starts_per_hour * observed / HOUR)
    mean = mean_burn_s if mean_burn_s is not None else (120.0 if short_share > 0.5 else 1200.0)
    return CycleStats(
        observed_s=observed,
        starts=starts,
        complete_burns=burns,
        burn_s=starts * mean,
        median_burn_s=600.0,
        p10_burn_s=300.0,
        p90_burn_s=1200.0,
        short_burns=round(short_share * burns),
    )


def codes(result) -> set[ReasonCode]:
    return {r.code for r in result.reasons}


def test_not_enough_days_or_burns() -> None:
    result = assess(3 * DAY, stats(5.0, 0.9), Share(0.1, DAY), Share(0.9, DAY))
    assert result.diagnosis is Diagnosis.NOT_ENOUGH_DATA
    assert result.reasons[0] == Reason(ReasonCode.MONITORED_DAYS, ReasonKind.DATA, 3.0, 7.0)
    few = assess(10 * DAY, stats(5.0, 0.9, burns=5), None, None)
    assert few.diagnosis is Diagnosis.NOT_ENOUGH_DATA
    assert Reason(ReasonCode.HEATING_BURNS, ReasonKind.DATA, 5, 20) in few.reasons


def reason(result, code: ReasonCode) -> Reason:
    return next(r for r in result.reasons if r.code is code)


def test_short_cycling_is_found_with_its_value_and_limit() -> None:
    result = assess(10 * DAY, stats(4.5, 0.7), Share(0.9, DAY), Share(0.05, DAY))
    assert result.diagnosis is Diagnosis.WORTH_A_LOOK
    assert {ReasonCode.FREQUENT_STARTS, ReasonCode.START_LOSS_HIGH} <= codes(result)
    frequent = reason(result, ReasonCode.FREQUENT_STARTS)
    assert frequent.kind is ReasonKind.PROBLEM
    assert frequent.value == pytest.approx(4.5)
    assert frequent.limit == 3.0


def test_the_starts_row_carries_their_split_by_trigger_and_its_cause() -> None:
    """I16.4: the starts row shows the window's starts by trigger; where they are frequent or
    in between, the likely cause too — VT's set-up where short calls from one or two rooms
    dominate."""
    split = StartSplit(call=80, restart=10, hot_water=5, unknown=5, short_calls=60)
    result = assess(10 * DAY, stats(4.5, 0.7), Share(0.9, DAY), None, start_split=split)
    frequent = reason(result, ReasonCode.FREQUENT_STARTS)
    assert (frequent.triggers, frequent.cause) == (split, Cause.VT_SETUP)
    some = assess(10 * DAY, stats(2.0, 0.1), Share(0.9, DAY), None, start_split=split)
    assert reason(some, ReasonCode.SOME_STARTS).cause is Cause.VT_SETUP
    few = reason(
        assess(10 * DAY, stats(1.0, 0.1), Share(0.9, DAY), None, start_split=split),
        ReasonCode.FEW_STARTS,
    )
    assert (few.triggers, few.cause) == (split, None)  # fine: no cause to name
    unknown = reason(assess(10 * DAY, stats(4.5, 0.7), None, None), ReasonCode.FREQUENT_STARTS)
    assert (unknown.triggers, unknown.cause) == (None, None)  # days kept before the split


@pytest.mark.parametrize(
    ("load", "cause"),
    [
        (Share(0.6, 2 * DAY), Cause.BOILER_MINIMUM),
        (Share(0.05, 2 * DAY), Cause.WATER),
        (Share(0.2, 2 * DAY), Cause.RESTARTS),
        (None, Cause.RESTARTS),
    ],
)
def test_restarts_point_to_the_lowest_output_by_the_load_share(
    load: Share | None, cause: Cause
) -> None:
    """The burner's own restarts dominating: the load often below the boiler's lowest output
    points to that output, rarely to the water; in between or unknown, both are named."""
    split = StartSplit(call=10, restart=80, hot_water=10)
    result = assess(10 * DAY, stats(4.5, 0.7), Share(0.9, DAY), load, start_split=split)
    assert reason(result, ReasonCode.FREQUENT_STARTS).cause is cause


def test_low_condensing_alone_is_worth_a_look() -> None:
    result = assess(10 * DAY, stats(1.0, 0.1), Share(0.2, DAY), Share(0.05, DAY))
    assert result.diagnosis is Diagnosis.WORTH_A_LOOK
    assert ReasonCode.LOW_CONDENSING in codes(result)


def test_load_often_below_min_power_is_information_where_the_burns_are_fine() -> None:
    """The owner's decision of 2026-11-30: with few starts and long burns, a load often below the
    boiler's minimum is information, not a problem — the cost below the minimum is large only
    where the boiler cycles fast (HEM-VAL-05). Its row says above which outdoor temperature, the
    boiler's lowest output and how long a burn lasts on average."""
    result = assess(
        10 * DAY, stats(1.0, 0.1), Share(0.9, DAY), Share(0.6, DAY), crossover=4.2, min_power_kw=3.0
    )
    assert result.diagnosis is Diagnosis.FINE
    load = reason(result, ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER)
    assert load.kind is ReasonKind.INFO
    assert (load.crossover, load.min_power_kw, load.mean_burn_s) == (4.2, 3.0, 1200.0)


def test_a_well_behaved_boiler_is_fine() -> None:
    result = assess(10 * DAY, stats(1.0, 0.1), Share(0.9, DAY), Share(0.05, DAY))
    assert result.diagnosis is Diagnosis.FINE
    assert codes(result) == {
        ReasonCode.FEW_STARTS,
        ReasonCode.START_LOSS_LOW,
        ReasonCode.GOOD_CONDENSING,
        ReasonCode.LOAD_RARELY_BELOW_MIN_POWER,
    }
    assert all(r.kind is ReasonKind.FINE for r in result.reasons)


def test_missing_inputs_are_named() -> None:
    """Only the starts and the fuel lost to starts checked, 2 of 4: not enough to call the
    boiler fine (S-32) — the checks made are counted, and the two missing inputs named."""
    result = assess(10 * DAY, stats(1.0, 0.1), None, None)
    assert result.diagnosis is Diagnosis.NOT_ENOUGH_DATA
    assert {ReasonCode.CONDENSING_UNKNOWN, ReasonCode.LOAD_UNKNOWN} <= codes(result)
    assert reason(result, ReasonCode.CHECKS_MADE) == Reason(
        ReasonCode.CHECKS_MADE, ReasonKind.DATA, 2, 3
    )


def test_load_below_min_share_over_heating_season_time() -> None:
    model = LoadModel(loss_coefficient=0.2, heating_threshold=15.0)  # 3 kW at 0 °C
    outdoor = Series([(0, -5.0), (HOUR, 5.0), (2 * HOUR, 10.0), (3 * HOUR, 20.0)])
    share = load_below_min_share(outdoor, model, 3.0, 0, 4 * HOUR)
    assert share.basis_s == 3 * HOUR  # the warm hour is outside the heating season
    assert share.value == pytest.approx(2 / 3)
    assert load_below_min_share(Series([(0, 20.0)]), model, 3.0, 0, HOUR).value is None


def test_a_non_condensing_boiler_is_not_judged_on_condensing() -> None:
    """A1: a boiler not built to condense runs its return hot on purpose — nothing to look at
    — and one that condenses often is no merit either."""
    options = DiagnosisOptions(condensing_boiler=False)
    hot_return = assess(10 * DAY, stats(1.0, 0.1), Share(0.0, DAY), Share(0.05, DAY), options)
    assert hot_return.diagnosis is Diagnosis.FINE
    condensing = assess(10 * DAY, stats(1.0, 0.1), Share(0.95, DAY), Share(0.05, DAY), options)
    assert not {
        ReasonCode.LOW_CONDENSING,
        ReasonCode.GOOD_CONDENSING,
        ReasonCode.CONDENSING_UNKNOWN,
    } & (codes(hot_return) | codes(condensing))


def test_shares_on_minutes_of_data_decide_nothing() -> None:
    """A6: the burn statistics need twenty complete burns; the condensing and load shares
    decided from any basis at all — five minutes of a known return made a diagnosis."""
    minutes = assess(10 * DAY, stats(1.0, 0.1), Share(0.0, 300.0), Share(0.9, 600.0))
    assert ReasonCode.CONDENSING_UNKNOWN in codes(minutes)
    assert ReasonCode.LOAD_UNKNOWN in codes(minutes)
    assert minutes.diagnosis is Diagnosis.NOT_ENOUGH_DATA  # 2 checks of 4 made (S-32)
    hours = assess(10 * DAY, stats(1.0, 0.1), Share(0.0, 20 * HOUR), Share(0.05, 3 * DAY))
    assert ReasonCode.LOW_CONDENSING in codes(hours)


def test_the_load_check_needs_a_confident_model() -> None:
    """T-43 (S-17): only rough answers — a default loss (0.3, as the floor area's estimate gave
    up to I8), the class default threshold — and a minimum power: the load is not judged, and
    the reason names what is missing; nothing of it can make the diagnosis. Trusted values
    judge it."""
    from custom_components.vtherm_smart_boiler.core.history import History
    from custom_components.vtherm_smart_boiler.core.monitor import diagnosis, summarize
    from custom_components.vtherm_smart_boiler.core.signals import Signal

    flame = Series[bool]([(0, False)])
    for k in range(int(8 * DAY // (30 * 60))):  # a 10-minute burn every half hour, 8 days
        flame.append(k * 1800 + 300, True)
        flame.append(k * 1800 + 900, False)
    history = History(
        signals={
            Signal.FLAME: flame,
            Signal.RETURN: Series([(0, 35.0)]),  # condensing: judged, fine
            Signal.DHW_ACTIVE: Series([(0, False)]),
            Signal.MODULATION: Series([(0, 50.0)]),
        },
        weather=Series([(0, 8.0)]),
    )
    rough = (
        ParameterSet()
        .with_estimate(
            ParameterKey.LOSS_COEFFICIENT,
            Estimate(150 * 80 / 1000 / 35, Source.DEFAULT, 0.3),
        )
        .with_estimate(ParameterKey.BOILER_MIN_POWER, Estimate(4.0, Source.ENTERED))
        .with_estimate(ParameterKey.BOILER_MAX_POWER, Estimate(24.0, Source.ENTERED))
    )

    def lacks(parameters: ParameterSet) -> LoadMissing | None:
        found = diagnosis(summarize(history, parameters, 0, 8 * DAY))
        return reason(found, ReasonCode.LOAD_UNKNOWN).detail

    summary = summarize(history, rough, 0, 8 * DAY)
    assert summary.load_below_min is None
    result = diagnosis(summary)
    load = reason(result, ReasonCode.LOAD_UNKNOWN)
    assert load.kind is ReasonKind.MISSING
    assert load.detail is LoadMissing.HOUSE
    assert not any(r.code is ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER for r in result.reasons)
    # One of the two values is half a model: the other is named.
    half = rough.with_estimate(ParameterKey.LOSS_COEFFICIENT, Estimate(0.2, Source.ENTERED))
    assert lacks(half) is LoadMissing.HEATING_THRESHOLD
    other = rough.with_estimate(ParameterKey.HEATING_THRESHOLD, Estimate(15.0, Source.ENTERED))
    assert lacks(other) is LoadMissing.HEAT_LOSS
    # Both trusted: judged — 1.4 kW at 8 °C, below the 4 kW minimum all the time.
    entered = half.with_estimate(ParameterKey.HEATING_THRESHOLD, Estimate(15.0, Source.ENTERED))
    judged = diagnosis(summarize(history, entered, 0, 8 * DAY))
    # The 4 kW minimum is 0.57 of the 7 kW design load (0.2 kW/K over 35 K): a large boiler.
    assert ReasonCode.LOAD_BELOW_MIN_LARGE_BOILER in codes(judged)
    # Without the highest output or the modulation the house cannot be measured at all.
    no_highest = rough.without(ParameterKey.BOILER_MAX_POWER, Source.ENTERED)
    assert lacks(no_highest) is LoadMissing.HEAT
    del history.signals[Signal.MODULATION]
    assert lacks(rough) is LoadMissing.HEAT
    # Without a minimum power, or without any outdoor temperature, that is named first.
    assert lacks(rough.without(ParameterKey.BOILER_MIN_POWER, Source.ENTERED)) is (
        LoadMissing.MIN_POWER
    )
    history.weather = Series()
    assert lacks(rough) is LoadMissing.OUTDOOR
    assert lacks(entered) is LoadMissing.OUTDOOR


_MODEL = LoadModel(0.2, 15.0)
LACKS = [
    # What the user can set comes before what is only measured, and before its parts.
    ("nothing at all", LoadBasis(heat_known=False), False, LoadMissing.MIN_POWER),
    ("no minimum power, the house known", LoadBasis(_MODEL), True, LoadMissing.MIN_POWER),
    ("no outdoor temperature", LoadBasis(_MODEL, 4.0), False, LoadMissing.OUTDOOR),
    ("no heat, no house", LoadBasis(None, 4.0, heat_known=False), True, LoadMissing.HEAT),
    (
        "no heat, one value known",
        LoadBasis(None, 4.0, loss_known=True, heat_known=False),
        True,
        LoadMissing.HEAT,
    ),
    ("no house", LoadBasis(None, 4.0), True, LoadMissing.HOUSE),
    (
        "the loss known",
        LoadBasis(None, 4.0, loss_known=True),
        True,
        LoadMissing.HEATING_THRESHOLD,
    ),
    (
        "the threshold known",
        LoadBasis(None, 4.0, threshold_known=True),
        True,
        LoadMissing.HEAT_LOSS,
    ),
    # A house measured before the modulation was unmapped is known still.
    (
        "everything known",
        LoadBasis(_MODEL, 4.0, loss_known=True, threshold_known=True, heat_known=False),
        True,
        None,
    ),
]


@pytest.mark.parametrize(
    ("basis", "outdoor_known", "missing"), [row[1:] for row in LACKS], ids=[row[0] for row in LACKS]
)
def test_the_load_check_names_one_missing_input(
    basis: LoadBasis, outdoor_known: bool, missing: LoadMissing | None
) -> None:
    """The one input to see to first, so that nobody waits for a measurement that cannot be
    made, nor looks for a field that is not there."""
    assert basis.missing(outdoor_known) is missing


@pytest.mark.parametrize(
    ("loss", "threshold", "known"),
    [
        (None, None, (False, False)),
        (Estimate(0.2, Source.MEASURED, 0.9), None, (True, False)),
        (None, Estimate(15.0, Source.MEASURED, 0.9), (False, True)),
        # Negative: measured, but not certain enough to decide anything.
        (Estimate(0.2, Source.MEASURED, 0.49), Estimate(15.0, Source.MEASURED, 0.9), (False, True)),
        (Estimate(0.2, Source.DEFAULT, 1.0), Estimate(15.0, Source.DEFAULT, 1.0), (False, False)),
        (Estimate(0.2, Source.MEASURED, 0.5), Estimate(15.0, Source.MEASURED, 0.5), (True, True)),
    ],
)
def test_the_load_basis_says_which_value_of_the_house_is_known(
    loss: Estimate | None, threshold: Estimate | None, known: tuple[bool, bool]
) -> None:
    """Each of the two values for itself, by the rule that lets the check use them."""
    parameters = ParameterSet()
    if loss is not None:
        parameters = parameters.with_estimate(ParameterKey.LOSS_COEFFICIENT, loss)
    if threshold is not None:
        parameters = parameters.with_estimate(ParameterKey.HEATING_THRESHOLD, threshold)
    basis = LoadBasis.from_parameters(parameters)
    assert (basis.loss_known, basis.threshold_known) == known
    assert (basis.model is not None) is all(known)


@pytest.mark.parametrize(
    ("modulation", "lowest", "highest", "known"),
    [
        (True, 4.0, 24.0, True),
        (False, 4.0, 24.0, False),
        (True, None, 24.0, False),
        (True, 4.0, None, False),
    ],
)
def test_the_heat_is_known_from_the_modulation_and_both_outputs(
    modulation: bool, lowest: float | None, highest: float | None, known: bool
) -> None:
    """Measuring the house needs the boiler's heat: its modulation and both its outputs."""
    parameters = ParameterSet()
    for key, value in (
        (ParameterKey.BOILER_MIN_POWER, lowest),
        (ParameterKey.BOILER_MAX_POWER, highest),
    ):
        if value is not None:
            parameters = parameters.with_estimate(key, Estimate(value, Source.ENTERED))
    assert LoadBasis.from_parameters(parameters, modulation=modulation).heat_known is known


def test_a_load_share_over_too_little_time_waits_for_the_outdoor_temperature() -> None:
    """Nothing missing in the house or the boiler, and under a day of outdoor temperature in
    heating weather: that is what is named, never the house."""
    short = assess(10 * DAY, stats(1.0, 0.1), Share(0.9, DAY), Share(0.9, 600.0))
    assert reason(short, ReasonCode.LOAD_UNKNOWN).detail is LoadMissing.OUTDOOR
    none = assess(10 * DAY, stats(1.0, 0.1), Share(0.9, DAY), Share(None, 0.0))
    assert reason(none, ReasonCode.LOAD_UNKNOWN).detail is LoadMissing.OUTDOOR


def test_fine_needs_three_of_four_checks_made() -> None:
    """S-32: "fine" rests on at least 3 of the 4 checks — starts, the fuel lost to starts,
    condensing, load — with a known input; with 2 it is "not enough data", saying how many were
    made. A non-condensing boiler has 3 checks and needs 2."""
    two = assess(10 * DAY, stats(1.0, 0.1), None, None)
    assert two.diagnosis is Diagnosis.NOT_ENOUGH_DATA
    assert reason(two, ReasonCode.CHECKS_MADE).value == 2
    assert reason(two, ReasonCode.CHECKS_MADE).limit == 3
    for condensing, load in ((Share(0.9, DAY), None), (None, Share(0.05, DAY))):
        three = assess(10 * DAY, stats(1.0, 0.1), condensing, load)
        assert three.diagnosis is Diagnosis.FINE
        assert ReasonCode.CHECKS_MADE not in codes(three)
    # A value between "fine" and "problem" is checked all the same: 2.0 starts an hour, 65 %.
    between = assess(10 * DAY, stats(2.0, 0.1), Share(0.65, DAY), None)
    assert between.diagnosis is Diagnosis.FINE
    non_condensing = DiagnosisOptions(condensing_boiler=False)
    enough = assess(10 * DAY, stats(1.0, 0.1), None, None, non_condensing)
    assert enough.diagnosis is Diagnosis.FINE  # starts and the fuel lost to starts: 2 of 3
    assert reason(enough, ReasonCode.LOAD_UNKNOWN).kind is ReasonKind.MISSING


def test_any_problem_found_is_worth_a_look() -> None:
    """I15.3 (decision 10): a problem found makes the boiler worth a look, whatever it is and
    however few checks were made; nothing says whether control would change it — the
    diagnosis is the boiler's own condition, not advice on control."""
    for heating, condensing, load in (
        (stats(4.5, 0.1), None, None),  # frequent starts alone
        (stats(1.0, 0.9), None, None),  # much fuel lost to starts alone
        (stats(1.0, 0.1), Share(0.2, DAY), None),  # little condensing
        (stats(1.0, 0.1), Share(0.9, DAY), Share(0.6, DAY)),  # a large boiler, below
    ):
        result = assess(10 * DAY, heating, condensing, load, min_to_design=0.6)
        assert result.diagnosis is Diagnosis.WORTH_A_LOOK
        assert any(r.kind is ReasonKind.PROBLEM for r in result.reasons)
        assert ReasonCode.CHECKS_MADE not in codes(result)
    names = {field.name for field in fields(Reason)}
    assert not {"changed_by_control", "control"} & names
    assert {d.value for d in Diagnosis} == {"fine", "worth_a_look", "not_enough_data"}


def test_without_a_flame_signal_the_diagnosis_says_so() -> None:
    """S-43: no burner signal mapped — the diagnosis stays "not enough data", with that reason,
    whatever else is known."""
    result = assess(
        10 * DAY, stats(4.5, 0.7), Share(0.2, DAY), Share(0.6, DAY), burner_signal=False
    )
    assert result.diagnosis is Diagnosis.NOT_ENOUGH_DATA
    assert result.reasons == (Reason(ReasonCode.NO_BURNER_SIGNAL, ReasonKind.DATA),)


def test_the_load_share_uses_the_current_model_on_stored_days() -> None:
    """P-91: each day keeps seconds per whole °C of outdoor temperature (−30…+30 °C, the ends
    clamped), not a share computed with the model of its day; the load share is computed from
    them with the model and minimum power of now — a later measured loss changes it for every
    stored day. Days stored before, without it, are left out of the load check."""
    from custom_components.vtherm_smart_boiler.core.daily import (
        DaySummary,
        diagnosis_over_days,
        outdoor_distribution,
    )

    outdoor = Series([(0, -35.2), (HOUR, 2.4), (2 * HOUR, 2.6), (3 * HOUR, 41.0), (4 * HOUR, None)])
    assert outdoor_distribution(outdoor, 0, 5 * HOUR) == (
        (-30, HOUR),
        (2, HOUR),
        (3, HOUR),
        (30, HOUR),
    )
    assert outdoor_distribution(Series([(0, None)]), 0, HOUR) == ()  # known nowhere: nothing

    def day(index: int) -> DaySummary:
        """Twelve hours at 0 °C and twelve at 10 °C; a burn an hour, condensing well."""
        return replace(
            DaySummary.empty(index * DAY, (index + 1) * DAY),
            observed_s=DAY, starts=24, complete_burns=24, burn_s=6 * HOUR, heating_s=DAY,
            condensing_s=6 * HOUR, condensing_basis_s=6 * HOUR,
            outdoor_s=((0, 12 * HOUR), (10, 12 * HOUR)),
        )  # fmt: skip

    days = [day(index) for index in range(10)]

    def parameters(loss: float) -> ParameterSet:
        return (
            ParameterSet()
            .with_estimate(ParameterKey.LOSS_COEFFICIENT, Estimate(loss, Source.ENTERED))
            .with_estimate(ParameterKey.HEATING_THRESHOLD, Estimate(15.0, Source.ENTERED))
            .with_estimate(ParameterKey.BOILER_MIN_POWER, Estimate(2.5, Source.ENTERED))
        )

    def diagnosis_with(loss: float, kept: list[DaySummary]):
        basis = LoadBasis.from_parameters(parameters(loss))
        return diagnosis_over_days(kept, OPTIONS, load=basis)

    # 0.2 kW/K: 3 kW at 0 °C, 1 kW at 10 °C — below the 2.5 kW minimum at 10 °C, the band the
    # average season holds 955 hours in against 1,553 at 0 °C; the minimum is 2.5 / 7 of the
    # design load (0.2 kW/K over 20 − (−15) K). The house needs 2.5 kW at 15 − 2.5 / 0.2 °C.
    below = reason(diagnosis_with(0.2, days), ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER)
    assert below.min_to_design == pytest.approx(2.5 / 7)
    assert below.value == pytest.approx(955 / (1553 + 955))
    assert (below.crossover, below.min_power_kw) == (pytest.approx(2.5), 2.5)
    assert below.mean_burn_s == pytest.approx(15 * 60)  # 6 hours over 24 starts
    # The same stored days with a larger loss: 2.5 kW at 12.5 °C, 10 °C (9.5 to 10.5 °C) never
    # below — I22.11: a degree counts above the crossover only for its part above it.
    rarely = reason(diagnosis_with(1.0, days), ReasonCode.LOAD_RARELY_BELOW_MIN_POWER)
    assert rarely.value == pytest.approx(0.0)
    # Days stored before the distribution was kept count for everything but the load.
    old = [replace(d, outdoor_s=None) for d in days]
    unknown = diagnosis_with(0.2, old)
    assert reason(unknown, ReasonCode.LOAD_UNKNOWN).kind is ReasonKind.MISSING
    assert unknown.diagnosis is Diagnosis.FINE  # starts, start loss, condensing: 3 checked
    mixed = [*old[:5], *days[5:]]
    assert reason(diagnosis_with(0.2, mixed), ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER).value == (
        pytest.approx(955 / (1553 + 955))
    )
    # A stored day round-trips its distribution; an old stored day reads none.
    assert DaySummary.from_dict(days[0].to_dict()) == days[0]
    legacy = {k: v for k, v in days[0].to_dict().items() if k != "outdoor_s"}
    assert DaySummary.from_dict(legacy).outdoor_s is None


def test_the_condensing_rows_carry_the_return_they_are_judged_by() -> None:
    """Each condensing row carries the return below which the boiler condenses — the fuel's, as
    the caller gives it — and the mean return, so its text can say what the share means."""
    low = assess(10 * DAY, stats(1.0, 0.1), Share(0.2, DAY), None, mean_return=58.0)
    found = reason(low, ReasonCode.LOW_CONDENSING)
    assert (found.condensing_return, found.mean_return) == (DEFAULT_CONDENSING_RETURN, 58.0)
    assert found.detail is None
    lpg = assess(10 * DAY, stats(1.0, 0.1), Share(0.95, DAY), None, condensing_return=51.0)
    assert reason(lpg, ReasonCode.GOOD_CONDENSING).condensing_return == 51.0
    assert reason(lpg, ReasonCode.FEW_STARTS).condensing_return is None


# --- P-115: the diagnosis's precedence, as a table -----------------------------------------------
# Several findings at once, and what wins: no flame signal, then too little data, then any
# problem found, then too few checks made, then "fine". The table the split of ``assess`` must
# keep green; each reason as (code, kind, detail), in order.

_NON_CONDENSING = DiagnosisOptions(condensing_boiler=False)
P, F, M, D = ReasonKind.PROBLEM, ReasonKind.FINE, ReasonKind.MISSING, ReasonKind.DATA
I = ReasonKind.INFO  # noqa: E741
C = ReasonCode

PRECEDENCE = [
    (
        "no flame signal beats short monitoring and problems",
        {
            "days": 2,
            "heating": stats(5.0, 0.9, burns=3),
            "condensing": 0.1,
            "load": 0.9,
            "burner": False,
        },
        Diagnosis.NOT_ENOUGH_DATA,
        [(C.NO_BURNER_SIGNAL, D, None)],
    ),
    (
        "too few days beat a problem",
        {"days": 3, "heating": stats(5.0, 0.9), "condensing": 0.1, "load": 0.9},
        Diagnosis.NOT_ENOUGH_DATA,
        [(C.MONITORED_DAYS, D, None), (C.HEATING_BURNS, D, None)],
    ),
    (
        "too few burns, the days enough",
        {"days": 10, "heating": stats(5.0, 0.9, burns=5), "condensing": 0.1},
        Diagnosis.NOT_ENOUGH_DATA,
        [(C.MONITORED_DAYS, D, None), (C.HEATING_BURNS, D, None)],
    ),
    (
        "a problem beats too few checks made",
        {"days": 10, "heating": stats(2.0, 0.3), "condensing": 0.1},
        Diagnosis.WORTH_A_LOOK,
        [
            (C.SOME_STARTS, I, None),
            (C.START_LOSS_LOW, F, None),
            (C.LOW_CONDENSING, P, None),
            (C.LOAD_UNKNOWN, M, LoadMissing.OUTDOOR),
        ],
    ),
    (
        "several problems, enough checks made",
        {"days": 10, "heating": stats(5.0, 0.9), "condensing": 0.9, "load": 0.5},
        Diagnosis.WORTH_A_LOOK,
        [
            (C.FREQUENT_STARTS, P, None),
            (C.START_LOSS_HIGH, P, None),
            (C.GOOD_CONDENSING, F, None),
            (C.LOAD_BELOW_MIN_FAST_CYCLES, P, None),
        ],
    ),
    (
        "too few checks made: named first",
        {"days": 10, "heating": stats(2.0, 0.3)},
        Diagnosis.NOT_ENOUGH_DATA,
        [
            (C.CHECKS_MADE, D, None),
            (C.SOME_STARTS, I, None),
            (C.START_LOSS_LOW, F, None),
            (C.CONDENSING_UNKNOWN, M, None),
            (C.LOAD_UNKNOWN, M, LoadMissing.OUTDOOR),
        ],
    ),
    (
        "a boiler not built to condense: two of three checks",
        {"days": 10, "heating": stats(2.0, 0.3), "condensing": 0.1, "options": _NON_CONDENSING},
        Diagnosis.FINE,
        [
            (C.SOME_STARTS, I, None),
            (C.START_LOSS_LOW, F, None),
            (C.LOAD_UNKNOWN, M, LoadMissing.OUTDOOR),
        ],
    ),
    (
        "minutes of a known return decide nothing",
        {
            "days": 10,
            "heating": stats(2.0, 0.3),
            "condensing": 0.1,
            "condensing_s": 600.0,
            "load": 0.5,
        },
        Diagnosis.FINE,
        [
            (C.SOME_STARTS, I, None),
            (C.START_LOSS_LOW, F, None),
            (C.CONDENSING_UNKNOWN, M, None),
            (C.LOAD_OFTEN_BELOW_MIN_POWER, I, None),
        ],
    ),
    (
        "what the load check lacks is named",
        {
            "days": 10,
            "heating": stats(1.0, 0.1),
            "condensing": 0.9,
            "load_missing": LoadMissing.HOUSE,
        },
        Diagnosis.FINE,
        [
            (C.FEW_STARTS, F, None),
            (C.START_LOSS_LOW, F, None),
            (C.GOOD_CONDENSING, F, None),
            (C.LOAD_UNKNOWN, M, LoadMissing.HOUSE),
        ],
    ),
    (
        "a load between rarely and often: information",
        {"days": 10, "heating": stats(1.0, 0.1), "condensing": 0.9, "load": 0.2},
        Diagnosis.FINE,
        [
            (C.FEW_STARTS, F, None),
            (C.START_LOSS_LOW, F, None),
            (C.GOOD_CONDENSING, F, None),
            (C.LOAD_SOMETIMES_BELOW_MIN_POWER, I, None),
        ],
    ),
    (
        "the starts unknown: not checked, three of four enough",
        {
            "days": 10,
            "heating": replace(stats(1.0, 0.1), active_s=0.0),
            "condensing": 0.9,
            "load": 0.05,
        },
        Diagnosis.FINE,
        [
            (C.START_LOSS_LOW, F, None),
            (C.GOOD_CONDENSING, F, None),
            (C.LOAD_RARELY_BELOW_MIN_POWER, F, None),
        ],
    ),
    (
        "all fine",
        {"days": 10, "heating": stats(1.0, 0.1), "condensing": 0.9, "load": 0.05},
        Diagnosis.FINE,
        [
            (C.FEW_STARTS, F, None),
            (C.START_LOSS_LOW, F, None),
            (C.GOOD_CONDENSING, F, None),
            (C.LOAD_RARELY_BELOW_MIN_POWER, F, None),
        ],
    ),
]


@pytest.mark.parametrize(
    ("given", "diagnosis", "reasons"),
    [row[1:] for row in PRECEDENCE],
    ids=[row[0] for row in PRECEDENCE],
)
def test_the_precedence_of_the_diagnosis(
    given: dict, diagnosis: Diagnosis, reasons: list[tuple]
) -> None:
    """P-115: the diagnosis and exactly these reasons, in this order, for each set of findings —
    the checks' own order: the starts, the fuel lost to starts, condensing, the load (the page
    sorts them by kind)."""
    condensing = given.get("condensing")
    load = given.get("load")
    result = assess(
        given["days"] * DAY,
        given["heating"],
        None if condensing is None else Share(condensing, given.get("condensing_s", DAY)),
        None if load is None else Share(load, DAY),
        given.get("options", OPTIONS),
        load_missing=given.get("load_missing"),
        burner_signal=given.get("burner", True),
    )
    assert result.diagnosis is diagnosis
    assert [(r.code, r.kind, r.detail) for r in result.reasons] == reasons


def test_the_stored_load_share_counts_heating_season_time_only() -> None:
    """TB-24 (P-91): an hour each at 0, 10 and 20 °C, the season below 15 °C, the load equal to
    the 1.5 kW minimum at 7.5 °C: the hour at 20 °C is outside the season; the hour at 10 °C is
    below it, weighed by its band's 955 hours of the average season against the 0 °C band's
    1,553 (2026-11-30). I22.11: 15 °C holds 14.5 to 15.5 °C, half of it in the season; 16 °C
    none."""
    from custom_components.vtherm_smart_boiler.core.season import (
        banded_load_share,
        reference_weights,
    )

    weights, _ = reference_weights([])
    model = LoadModel(loss_coefficient=0.2, heating_threshold=15.0)
    share = banded_load_share(((0, HOUR), (10, HOUR), (20, HOUR)), model, 1.5, weights)
    assert (share.value, share.basis_s) == (pytest.approx(955 / (1553 + 955)), 2 * HOUR)
    assert banded_load_share(((15, HOUR),), model, 1.5, weights) == Share(1.0, HOUR / 2)
    assert banded_load_share(((16, HOUR),), model, 1.5, weights).value is None


# --- Mutation testing (2026-10-12): exact limits, checks counted once, data limits ---------------


def test_the_load_share_at_its_exact_bounds() -> None:
    """Negative: outdoor exactly at the heating threshold is outside the season; exactly at the
    crossover the load equals the minimum power, not below it; a warm or unknown stretch first
    does not end the count; one second of season is a basis already. Stored whole degrees
    (I22.11): a degree whose upper edge is the crossover has no part above it, one whose lower
    edge is the threshold no part in the season."""
    from custom_components.vtherm_smart_boiler.core.season import (
        banded_load_share,
        reference_weights,
    )

    weights, _ = reference_weights([])

    model = LoadModel(loss_coefficient=0.5, heating_threshold=15.0)  # 2.5 kW at 10 °C
    outdoor = Series([(0, None), (HOUR, 15.0), (2 * HOUR, 10.0), (3 * HOUR, 12.0)])
    share = load_below_min_share(outdoor, model, 2.5, 0, 4 * HOUR)
    assert (share.value, share.basis_s) == (pytest.approx(0.5), 2 * HOUR)
    assert load_below_min_share(Series([(0, 0.0)]), model, 2.5, 0, 1.0) == Share(0.0, 1.0)
    edges = LoadModel(loss_coefficient=0.5, heating_threshold=15.5)  # 2.5 kW at 10.5 °C
    stored = ((20, HOUR), (16, HOUR), (10, HOUR), (12, HOUR))
    share = banded_load_share(stored, edges, 2.5, weights)  # 10 and 12 °C: one band
    assert (share.value, share.basis_s) == (pytest.approx(0.5), 2 * HOUR)
    assert banded_load_share(((0, 1.0),), model, 2.5, weights) == Share(0.0, 1.0)


def test_exactly_enough_data_is_enough() -> None:
    """Negative: exactly 90 % of the monitoring days, exactly the burns needed and exactly ten
    hours of a known return are enough — the diagnosis is not held back at its own limits."""
    options = DiagnosisOptions(min_days=10.0)  # 90 % of it: 9 days
    result = assess(
        9 * DAY, stats(1.0, 0.1, burns=20), Share(0.2, 10 * HOUR), Share(0.05, DAY), options
    )
    assert result.diagnosis is Diagnosis.WORTH_A_LOOK
    assert ReasonCode.LOW_CONDENSING in codes(result)


_UNKNOWN_STARTS = replace(stats(1.0, 0.1), active_s=0.0)  # no heating hour: starts unknown

CHECKS_COUNTED = [
    ("the starts unknown", _UNKNOWN_STARTS, None, None, OPTIONS, 1, 3),
    ("starts in between, cheap starts", stats(2.0, 0.1), None, None, OPTIONS, 2, 3),
    ("good condensing", _UNKNOWN_STARTS, 0.9, None, OPTIONS, 2, 3),
    ("condensing in between", _UNKNOWN_STARTS, 0.6, None, OPTIONS, 2, 3),
    ("load often below", _UNKNOWN_STARTS, None, 0.5, OPTIONS, 2, 3),
    ("load rarely below", _UNKNOWN_STARTS, None, 0.05, OPTIONS, 2, 3),
    ("load in between", _UNKNOWN_STARTS, None, 0.2, OPTIONS, 2, 3),
    ("not built to condense", _UNKNOWN_STARTS, 0.2, None, _NON_CONDENSING, 1, 2),
]


@pytest.mark.parametrize(
    ("heating", "condensing", "load", "options", "made", "needed"),
    [row[1:] for row in CHECKS_COUNTED],
    ids=[row[0] for row in CHECKS_COUNTED],
)
def test_each_check_made_counts_once(
    heating: CycleStats,
    condensing: float | None,
    load: float | None,
    options: DiagnosisOptions,
    made: int,
    needed: int,
) -> None:
    """Negative (S-32): a check made counts once, whatever it found; an unknown one, or
    condensing on a boiler not built to condense, not at all — one too many and "fine" would
    rest on too few checks."""
    result = assess(
        10 * DAY,
        heating,
        None if condensing is None else Share(condensing, DAY),
        None if load is None else Share(load, DAY),
        options,
    )
    assert result.diagnosis is Diagnosis.NOT_ENOUGH_DATA
    assert result.reasons[0] == Reason(ReasonCode.CHECKS_MADE, ReasonKind.DATA, made, needed)


CHECK_LIMITS = [
    (
        "starts at 3 and condensing at its low limit not problems; the loss and the load are",
        stats(3.0, 0.5, mean_burn_s=303.0),  # 3.2 s per start over 303 + 17 s: exactly 1 %
        0.5,
        0.3,
        (
            Reason(ReasonCode.SOME_STARTS, ReasonKind.INFO, 3.0, 1.5, upper=3.0),
            Reason(
                ReasonCode.START_LOSS_HIGH,
                ReasonKind.PROBLEM,
                0.01,
                0.01,
                very_short_share=0.0,
                short_share=0.5,
            ),
            Reason(
                ReasonCode.SOME_CONDENSING,
                ReasonKind.INFO,
                0.5,
                0.5,
                upper=0.9,
                condensing_return=DEFAULT_CONDENSING_RETURN,
            ),
            Reason(
                ReasonCode.LOAD_BELOW_MIN_FAST_CYCLES,
                ReasonKind.PROBLEM,
                0.3,
                0.3,
                mean_burn_s=303.0,
            ),
        ),
    ),
    (
        "few starts, the loss just under its limit and good condensing at the limit fine; load "
        "at the rare limit in between",
        stats(1.5, 0.6, mean_burn_s=304.0),
        0.9,
        0.1,
        (
            Reason(ReasonCode.FEW_STARTS, ReasonKind.FINE, 1.5, 1.5),
            Reason(
                ReasonCode.START_LOSS_LOW,
                ReasonKind.FINE,
                pytest.approx(3.2 / 321),
                0.01,
                very_short_share=0.0,  # I13.5: none of them under 3 minutes
                short_share=0.6,
            ),
            Reason(
                ReasonCode.GOOD_CONDENSING,
                ReasonKind.FINE,
                0.9,
                0.9,
                condensing_return=DEFAULT_CONDENSING_RETURN,
            ),
            Reason(
                ReasonCode.LOAD_SOMETIMES_BELOW_MIN_POWER,
                ReasonKind.INFO,
                0.1,
                0.1,
                upper=0.3,
                mean_burn_s=304.0,
            ),
        ),
    ),
    (
        "inside the limits: each value with its limit",
        stats(2.0, 0.1),
        0.2,
        0.05,
        (
            Reason(ReasonCode.SOME_STARTS, ReasonKind.INFO, 2.0, 1.5, upper=3.0),
            Reason(
                ReasonCode.START_LOSS_LOW,
                ReasonKind.FINE,
                pytest.approx(3.2 / 1217),
                0.01,
                very_short_share=0.0,
                short_share=0.1,
            ),
            Reason(
                ReasonCode.LOW_CONDENSING,
                ReasonKind.PROBLEM,
                0.2,
                0.5,
                condensing_return=DEFAULT_CONDENSING_RETURN,
            ),
            Reason(
                ReasonCode.LOAD_RARELY_BELOW_MIN_POWER,
                ReasonKind.FINE,
                0.05,
                0.1,
                mean_burn_s=1200.0,
            ),
        ),
    ),
]


@pytest.mark.parametrize(
    ("heating", "condensing", "load", "reasons"),
    [row[1:] for row in CHECK_LIMITS],
    ids=[row[0] for row in CHECK_LIMITS],
)
def test_each_check_at_its_exact_limit(
    heating: CycleStats, condensing: float, load: float, reasons: tuple[Reason, ...]
) -> None:
    """Negative: at exactly its limit a value falls on the documented side — starts above 3 an
    hour, a start loss from 1 %, a load from 30 % on are problems (the load because the boiler
    cycles fast); few starts up to 1.5, good condensing from 90 % (gas), a load below 10 % fine;
    starts, condensing and the load between their two limits are information, with both
    limits — and every reason carries value and limit."""
    result = assess(10 * DAY, heating, Share(condensing, DAY), Share(load, DAY))
    assert result.reasons == reasons


# --- 2026-11-30: the checks on the published evidence ------------------------------------------


def test_the_start_loss_follows_the_field_trials_model() -> None:
    """EST/GASTEC 2009 (Appendix B): 3.2 s of full input lost per start, over the burn plus the
    17 s of light-up. At full rate 1 % is a mean burn of 303 s, about 5 minutes; 3 minutes cost
    about 1.6 % (the table: 1.5 % against an hour's burn). Where the burner fired at a third of
    the boiler's highest output, a 15-minute burn costs as much as a 5-minute one at full rate.
    No start, no loss."""
    full = CycleStats(DAY, 100, 100, 100 * 303.0, None, None, None, 0)
    assert full.start_loss == pytest.approx(0.01)
    three = CycleStats(DAY, 10, 10, 10 * 180.0, None, None, None, 0)
    assert three.start_loss == pytest.approx(3.2 / 197)
    third = replace(CycleStats(DAY, 10, 10, 10 * 900.0, None, None, None, 0), full_rate_s=3000.0)
    assert third.start_loss == pytest.approx(3.2 / 317)
    assert CycleStats(DAY, 0, 0, 3600.0, None, None, None, 0).start_loss is None


def test_a_load_below_the_minimum_is_a_problem_only_for_a_large_boiler_or_fast_cycles() -> None:
    """Often below the boiler's minimum: information with long burns and few starts; a problem
    where the minimum is half the design load or more (Bennett and Elwell 2020: a plant size
    ratio above 3) — named first — or where the boiler starts often or its starts cost much
    (HEM-VAL-05). The minimum against the design load is shown beside."""
    calm = stats(1.0, 0.1)
    fine = (Share(0.9, DAY), Share(0.4, DAY))
    info = reason(assess(10 * DAY, calm, *fine, min_to_design=0.3), C.LOAD_OFTEN_BELOW_MIN_POWER)
    assert (info.kind, info.min_to_design) == (I, 0.3)
    large = assess(10 * DAY, calm, *fine, min_to_design=0.5)
    found = reason(large, C.LOAD_BELOW_MIN_LARGE_BOILER)
    assert (found.kind, found.value, found.limit, found.min_to_design) == (P, 0.4, 0.3, 0.5)
    assert large.diagnosis is Diagnosis.WORTH_A_LOOK
    for cycling in (stats(3.5, 0.1), stats(1.0, 0.9)):
        fast = assess(10 * DAY, cycling, *fine, min_to_design=0.3)
        assert reason(fast, C.LOAD_BELOW_MIN_FAST_CYCLES).kind is P
    both = assess(10 * DAY, stats(3.5, 0.9), *fine, min_to_design=0.6)
    assert C.LOAD_BELOW_MIN_LARGE_BOILER in codes(both)
    assert C.LOAD_BELOW_MIN_FAST_CYCLES not in codes(both)
    # Rarely below: fine whatever the ratio; the ratio unknown: information only.
    rarely = assess(10 * DAY, calm, Share(0.9, DAY), Share(0.05, DAY), min_to_design=0.6)
    assert reason(rarely, C.LOAD_RARELY_BELOW_MIN_POWER).min_to_design == 0.6
    unknown = assess(10 * DAY, calm, *fine)
    assert reason(unknown, C.LOAD_OFTEN_BELOW_MIN_POWER).min_to_design is None


def test_good_condensing_follows_the_fuel_and_shows_the_mean_return() -> None:
    """Butcher 2004 (BNL): good condensing from 90 % on gas — and where the fuel is not said —
    85 % on LPG, 75 % on oil. The mean return during heating burns beside each condensing
    reason (SAP 10.2, Tables D1–D3)."""
    from custom_components.vtherm_smart_boiler.core.diagnosis import good_condensing_for

    assert good_condensing_for("gas") == 0.9
    assert good_condensing_for("lpg") == 0.85
    assert good_condensing_for("oil") == 0.75
    for source in ("other", None, "electric"):
        assert good_condensing_for(source) == 0.9
    calm = stats(1.0, 0.1)
    oil = DiagnosisOptions(good_condensing_share=good_condensing_for("oil"))
    for share, options, code, kind, limit, upper in (
        (0.8, OPTIONS, C.SOME_CONDENSING, I, 0.5, 0.9),
        (0.8, oil, C.GOOD_CONDENSING, F, 0.75, None),
        (0.3, OPTIONS, C.LOW_CONDENSING, P, 0.5, None),
    ):
        result = assess(10 * DAY, calm, Share(share, DAY), None, options, mean_return=47.5)
        found = reason(result, code)
        assert (found.kind, found.mean_return) == (kind, 47.5)
        assert (found.limit, found.upper) == (limit, upper)


def test_a_diagnosis_is_provisional_until_21_heating_days() -> None:
    """The TEST trial of heat-loss meters (2022): 7 days of data scatter ±33 %, 21 about 15 %;
    a diagnosis on fewer than 21 days with heating is provisional, and so is one whose days
    were not counted; and one that has seen less than 60 % of its reference season, or no
    season at all (the owner's decision of 2026-11-30). "Not enough data" is never
    provisional."""
    good = (stats(1.0, 0.1), Share(0.9, DAY), Share(0.05, DAY))
    seen = Season(SeasonReference.AVERAGE_CLIMATE, 0.4, 1.0, 0.003, 0.9, 40.0)  # 60 % seen
    for days, season, provisional in (
        (7, seen, True),
        (20, seen, True),
        (21, seen, False),
        (None, seen, True),
        (21, None, True),
        (21, replace(seen, unseen=0.41), True),
    ):
        result = assess(10 * DAY, *good, heating_days=days, season=season)
        assert result.diagnosis is Diagnosis.FINE
        assert (result.provisional, result.heating_days) == (provisional, days)
    assert (result.season_unseen, result.season_reference) == (0.41, "average_climate")
    worth = assess(10 * DAY, stats(1.0, 0.1), Share(0.2, DAY), None, heating_days=9)
    assert (worth.diagnosis, worth.provisional) == (Diagnosis.WORTH_A_LOOK, True)
    short = assess(3 * DAY, *good, heating_days=3, season=seen)
    assert (short.diagnosis, short.provisional, short.heating_days, short.season_unseen) == (
        Diagnosis.NOT_ENOUGH_DATA,
        False,
        3,
        0.4,
    )
    judged = assess(10 * DAY, stats(1.0, 0.1), None, None, heating_days=25, season=seen)
    assert (judged.diagnosis, judged.provisional) == (Diagnosis.NOT_ENOUGH_DATA, False)


def test_the_weathers_checks_are_judged_as_over_the_season() -> None:
    """With a season, the starts, the start loss, the condensing share and the mean return are
    the season's; the data's sufficiency and the shares beside the loss stay the window's; the
    condensing share keeps the window's basis (10 hours at least)."""
    window = stats(1.0, 0.1)  # few starts, cheap starts, as measured
    season = Season(SeasonReference.OWN_YEAR, 0.1, 3.5, 0.015, 0.3, 58.0)
    result = assess(10 * DAY, window, Share(0.95, DAY), None, heating_days=25, season=season)
    assert reason(result, C.FREQUENT_STARTS).value == 3.5
    loss = reason(result, C.START_LOSS_HIGH)
    assert (loss.value, loss.short_share) == (0.015, 0.1)
    low = reason(result, C.LOW_CONDENSING)
    assert (low.value, low.mean_return) == (0.3, 58.0)
    hours = assess(10 * DAY, window, Share(0.95, HOUR), None, season=season)
    assert C.CONDENSING_UNKNOWN in codes(hours)


# --- I22.10, I22.12, I22.14: which method applies, why provisional, each figure's span ------------


def test_the_diagnosis_says_which_method_its_starts_were_judged_by() -> None:
    """I22.10: with a season, the starts are weighed by outdoor band ("season"); without one, as
    measured over the window ("plain") — the page says which applies. No flame signal: no
    method, as no starts."""
    window = stats(1.0, 0.1)
    season = Season(SeasonReference.AVERAGE_CLIMATE, 0.1, 2.0, 0.003, 0.9, 40.0)
    weighed = assess(10 * DAY, window, Share(0.9, DAY), None, heating_days=25, season=season)
    assert weighed.starts_method is StartsMethod.SEASON
    assert reason(weighed, C.SOME_STARTS).value == 2.0
    plain = assess(10 * DAY, window, Share(0.9, DAY), None, heating_days=25)
    assert plain.starts_method is StartsMethod.PLAIN
    assert reason(plain, C.FEW_STARTS).value == pytest.approx(1.0)
    short = assess(DAY, window, None, None, season=season)
    assert short.diagnosis is Diagnosis.NOT_ENOUGH_DATA
    assert short.starts_method is StartsMethod.SEASON
    blind = assess(10 * DAY, window, None, None, burner_signal=False)
    assert blind.starts_method is None


@pytest.mark.parametrize(
    ("days", "unseen", "cause"),
    [
        (25, 0.1, None),  # firm: no cause
        (20, 0.1, ProvisionalCause.TOO_FEW_DAYS),
        (None, 0.1, ProvisionalCause.TOO_FEW_DAYS),  # days not counted
        (25, None, ProvisionalCause.DAYS_WITHOUT_BANDS),  # no season: days without bands
        (25, 0.41, ProvisionalCause.SEASON_NOT_SEEN),
        (20, None, ProvisionalCause.TOO_FEW_DAYS),  # both: the days first
        (20, 0.41, ProvisionalCause.TOO_FEW_DAYS),
    ],
)
def test_a_provisional_diagnosis_says_why(
    days: int | None, unseen: float | None, cause: ProvisionalCause | None
) -> None:
    """I22.10: "provisional" names its cause — too few days with heating (or not counted), the
    window's days without bands so no season to weigh to, or too little of the season seen;
    where several apply, the days first, then the bands."""
    reference = SeasonReference.AVERAGE_CLIMATE
    season = None if unseen is None else Season(reference, unseen, 1.0, 0.003, 0.9, 40.0)
    result = assess(10 * DAY, stats(1.0, 0.1), Share(0.9, DAY), Share(0.05, DAY),
                    heating_days=days, season=season)  # fmt: skip
    assert result.diagnosis is Diagnosis.FINE
    assert (result.provisional, result.provisional_cause) == (cause is not None, cause)


def test_not_enough_data_is_never_provisional_so_has_no_cause() -> None:
    """Negative: "not enough data" and too few checks are never provisional — no cause."""
    short = assess(3 * DAY, stats(1.0, 0.1), Share(0.9, DAY), None, heating_days=3)
    assert (short.provisional, short.provisional_cause) == (False, None)
    few = assess(10 * DAY, stats(1.0, 0.1), None, None, heating_days=3)
    assert few.diagnosis is Diagnosis.NOT_ENOUGH_DATA
    assert (few.provisional, few.provisional_cause) == (False, None)


def test_the_mean_return_and_the_triggers_carry_the_days_they_cover() -> None:
    """I22.12: the mean return covers the days that kept its integral, the starts by trigger the
    days that kept the split — each says how many; none known, no span."""
    split = StartSplit(call=60, restart=10)
    result = assess(
        10 * DAY, stats(4.5, 0.7), Share(0.7, DAY), None, mean_return=48.0, mean_return_days=12,
        start_split=split, triggers_days=9,
    )  # fmt: skip
    assert reason(result, C.FREQUENT_STARTS).triggers_days == 9
    some = reason(result, C.SOME_CONDENSING)
    assert (some.mean_return, some.mean_return_days) == (48.0, 12)
    bare = assess(10 * DAY, stats(4.5, 0.7), Share(0.7, DAY), None, mean_return_days=12,
                  triggers_days=9)  # fmt: skip
    assert reason(bare, C.FREQUENT_STARTS).triggers_days is None  # no split: no span
    assert reason(bare, C.SOME_CONDENSING).mean_return_days is None  # no mean: no span


def test_the_days_read_back_are_the_kept_days_before_monitoring_began() -> None:
    """I22.14: the kept days that ended by the moment monitoring began were read back from the
    recorder; a day under way then counts as monitored. No moment, or one not a number: none."""
    result = DiagnosisResult(Diagnosis.FINE, kept_day_ends=(DAY, 2 * DAY, 3 * DAY, 4 * DAY))
    assert result.days_read_back(2 * DAY) == 2
    assert result.days_read_back(2.5 * DAY) == 2
    assert result.days_read_back(0.0) == 0
    assert result.days_read_back(10 * DAY) == 4
    assert result.days_read_back(None) is None
    assert result.days_read_back(float("nan")) is None
    assert DiagnosisResult(Diagnosis.FINE).days_read_back(2 * DAY) == 0


# --- I13.4: the boiler's outputs against the house's design load -----------------------------


def _with(**values: Estimate) -> ParameterSet:
    parameters = ParameterSet()
    for key, estimate in values.items():
        parameters = parameters.with_estimate(ParameterKey(key), estimate)
    return parameters


def test_the_sizing_shows_both_outputs_and_the_design_load() -> None:
    """The boiler's 4 and 25 kW against a design load of 0.25 kW/K over 20 − (−15) K: 8.75 kW
    at −15 °C, the defaults of the design and indoor temperatures. Its lowest output, 46 % of
    the design load, is not too large: too large from half of it (Bennett and Elwell 2020)."""
    sizing = Sizing.from_parameters(
        _with(
            boiler_min_power=Estimate(4.0, Source.ENTERED),
            boiler_max_power=Estimate(25.0, Source.ENTERED),
            loss_coefficient=Estimate(0.25, Source.ENTERED),
        )
    )
    assert sizing == Sizing(4.0, 25.0, pytest.approx(8.75), -15.0)
    assert sizing is not None
    assert sizing.min_to_design == pytest.approx(4.0 / 8.75)
    assert (sizing.large_from, sizing.too_large) == (LARGE_MIN_POWER, False)
    assert Sizing(4.0, None, 8.0, -15.0).too_large is True  # exactly half: too large
    assert Sizing(4.0, None, 8.0, -15.0, large_from=0.6).too_large is False


def test_the_design_load_takes_the_users_temperatures() -> None:
    """An entered design outdoor (−20 °C) and indoor (21 °C): 0.2 · 41 = 8.2 kW at −20 °C."""
    sizing = Sizing.from_parameters(
        _with(
            loss_coefficient=Estimate(0.2, Source.MEASURED, 0.8),
            design_outdoor=Estimate(-20.0, Source.ENTERED),
            indoor_reference=Estimate(21.0, Source.ENTERED),
        )
    )
    assert sizing == Sizing(None, None, pytest.approx(8.2), -20.0)


def test_an_untrusted_loss_gives_no_design_load() -> None:
    """A measured loss without the confidence the plugin counts gives no design load (S-17); the
    boiler's output is shown alone, and nothing said about its size."""
    sizing = Sizing.from_parameters(
        _with(
            boiler_min_power=Estimate(4.0, Source.ENTERED),
            loss_coefficient=Estimate(0.25, Source.MEASURED, 0.3),
        )
    )
    assert sizing == Sizing(4.0, None, None, None)
    assert sizing is not None
    assert sizing.min_to_design is None
    assert sizing.too_large is None
    assert Sizing(4.0, None, 0.0, -15.0).min_to_design is None  # no load to compare with


def test_no_sizing_without_any_of_them() -> None:
    assert Sizing.from_parameters(ParameterSet()) is None
    assert assess(10 * DAY, stats(1.0, 0.1), None, None).sizing is None
