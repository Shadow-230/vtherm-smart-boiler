"""Verdict: enough data, problems and fine findings, load against the boiler's minimum power."""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.vtherm_smart_boiler.core.building import LoadModel
from custom_components.vtherm_smart_boiler.core.metrics import CycleStats, Share
from custom_components.vtherm_smart_boiler.core.parameters import (
    Estimate,
    ParameterKey,
    ParameterSet,
    Source,
)
from custom_components.vtherm_smart_boiler.core.season import Season, SeasonReference
from custom_components.vtherm_smart_boiler.core.series import Series
from custom_components.vtherm_smart_boiler.core.verdict import (
    ESTIMATE_ONLY,
    WATER_NOT_CONTROLLED,
    Reason,
    ReasonCode,
    ReasonKind,
    Sizing,
    Verdict,
    VerdictOptions,
    assess,
    load_below_min_share,
)

# The water-temperature path (a flow-setpoint boiler) and the relay path (an on/off boiler).
FLOW_SETPOINT = VerdictOptions(control_sets_water=True)
RELAY = VerdictOptions(control_sets_water=False)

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
    assert result.verdict is Verdict.NOT_ENOUGH_DATA
    assert result.reasons[0] == Reason(ReasonCode.MONITORED_DAYS, ReasonKind.DATA, 3.0, 7.0)
    few = assess(10 * DAY, stats(5.0, 0.9, burns=5), None, None)
    assert few.verdict is Verdict.NOT_ENOUGH_DATA
    assert Reason(ReasonCode.HEATING_BURNS, ReasonKind.DATA, 5, 20) in few.reasons


def reason(result, code: ReasonCode) -> Reason:
    return next(r for r in result.reasons if r.code is code)


def test_short_cycling_is_found_with_its_value_and_limit() -> None:
    result = assess(10 * DAY, stats(4.5, 0.7), Share(0.9, DAY), Share(0.05, DAY), FLOW_SETPOINT)
    assert {ReasonCode.FREQUENT_STARTS, ReasonCode.START_LOSS_HIGH} <= codes(result)
    frequent = reason(result, ReasonCode.FREQUENT_STARTS)
    assert frequent.kind is ReasonKind.PROBLEM
    assert frequent.value == pytest.approx(4.5)
    assert frequent.limit == 3.0


def test_low_condensing_alone_is_worth_it_where_control_sets_the_water() -> None:
    result = assess(10 * DAY, stats(1.0, 0.1), Share(0.2, DAY), Share(0.05, DAY), FLOW_SETPOINT)
    assert result.verdict is Verdict.WORTH_IT
    assert ReasonCode.LOW_CONDENSING in codes(result)


def test_load_often_below_min_power_is_information_where_the_burns_are_fine() -> None:
    """The owner's decision of 2026-11-30: with few starts and long burns, a load often below the
    boiler's minimum is information, not a problem — the cost below the minimum is large only
    where the boiler cycles fast (HEM-VAL-05)."""
    result = assess(10 * DAY, stats(1.0, 0.1), Share(0.9, DAY), Share(0.6, DAY), FLOW_SETPOINT)
    assert result.verdict is Verdict.NOT_WORTH_IT
    load = reason(result, ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER)
    assert load.kind is ReasonKind.INFO
    assert load.changed_by_control is None


def test_well_behaved_boiler_is_not_worth_it() -> None:
    result = assess(10 * DAY, stats(1.0, 0.1), Share(0.9, DAY), Share(0.05, DAY))
    assert result.verdict is Verdict.NOT_WORTH_IT
    assert codes(result) == {
        ReasonCode.FEW_STARTS,
        ReasonCode.START_LOSS_LOW,
        ReasonCode.GOOD_CONDENSING,
        ReasonCode.LOAD_RARELY_BELOW_MIN_POWER,
    }
    assert all(r.kind is ReasonKind.FINE for r in result.reasons)


def test_missing_inputs_are_named() -> None:
    """Only the starts and the burn length judged, 2 of 4: not enough to say "not worth it"
    (S-32) — and the two missing inputs are named."""
    result = assess(10 * DAY, stats(2.0, 0.3), None, None)
    assert result.verdict is Verdict.NOT_ENOUGH_DATA
    assert {ReasonCode.CONDENSING_UNKNOWN, ReasonCode.LOAD_UNKNOWN} <= codes(result)
    assert reason(result, ReasonCode.CRITERIA_JUDGED) == Reason(
        ReasonCode.CRITERIA_JUDGED, ReasonKind.DATA, 2, 3
    )


def test_load_below_min_share_over_heating_season_time() -> None:
    model = LoadModel(loss_coefficient=0.2, heating_threshold=15.0)  # 3 kW at 0 °C
    outdoor = Series([(0, -5.0), (HOUR, 5.0), (2 * HOUR, 10.0), (3 * HOUR, 20.0)])
    share = load_below_min_share(outdoor, model, 3.0, 0, 4 * HOUR)
    assert share.basis_s == 3 * HOUR  # the warm hour is outside the heating season
    assert share.value == pytest.approx(2 / 3)
    assert load_below_min_share(Series([(0, 20.0)]), model, 3.0, 0, HOUR).value is None


def test_a_non_condensing_boiler_is_not_judged_on_condensing() -> None:
    """A1: a boiler not built to condense runs its return hot on purpose — no reason to enable
    control — and one that condenses often is no merit either."""
    options = replace(FLOW_SETPOINT, condensing_boiler=False)
    hot_return = assess(10 * DAY, stats(1.0, 0.1), Share(0.0, DAY), Share(0.05, DAY), options)
    assert hot_return.verdict is Verdict.NOT_WORTH_IT
    condensing = assess(10 * DAY, stats(1.0, 0.1), Share(0.95, DAY), Share(0.05, DAY), options)
    assert not {
        ReasonCode.LOW_CONDENSING,
        ReasonCode.GOOD_CONDENSING,
        ReasonCode.CONDENSING_UNKNOWN,
    } & (codes(hot_return) | codes(condensing))


def test_shares_on_minutes_of_data_decide_nothing() -> None:
    """A6: the burn statistics need twenty complete burns; the condensing and load shares
    decided from any basis at all — five minutes of a known return made a verdict."""
    minutes = assess(10 * DAY, stats(1.0, 0.1), Share(0.0, 300.0), Share(0.9, 600.0))
    assert ReasonCode.CONDENSING_UNKNOWN in codes(minutes)
    assert ReasonCode.LOAD_UNKNOWN in codes(minutes)
    assert minutes.verdict is Verdict.NOT_ENOUGH_DATA  # 2 criteria of 4 judged (S-32)
    hours = assess(10 * DAY, stats(1.0, 0.1), Share(0.0, 20 * HOUR), Share(0.05, 3 * DAY))
    assert ReasonCode.LOW_CONDENSING in codes(hours)


def test_the_verdict_load_criterion_needs_a_confident_model() -> None:
    """T-43 (S-17): only rough answers — a default loss (0.3, as the floor area's estimate gave
    up to I8), the class default threshold — and a minimum power: the load is not judged, and
    the reason says the model is an estimate only; nothing of it can make the verdict. Entered
    values judge it."""
    from custom_components.vtherm_smart_boiler.core.history import History
    from custom_components.vtherm_smart_boiler.core.monitor import summarize, verdict
    from custom_components.vtherm_smart_boiler.core.parameters import (
        Estimate,
        ParameterKey,
        ParameterSet,
        Source,
    )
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
    )
    summary = summarize(history, rough, 0, 8 * DAY)
    assert summary.load_below_min is None
    result = verdict(summary)
    load = reason(result, ReasonCode.LOAD_UNKNOWN)
    assert load.kind is ReasonKind.MISSING
    assert load.detail == ESTIMATE_ONLY
    assert not any(r.code is ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER for r in result.reasons)
    # The user's own loss with the default threshold is half a model: an estimate still.
    half = rough.with_estimate(ParameterKey.LOSS_COEFFICIENT, Estimate(0.2, Source.ENTERED))
    assert reason(verdict(summarize(history, half, 0, 8 * DAY)), ReasonCode.LOAD_UNKNOWN).detail
    # Both entered: judged — 1.4 kW at 8 °C, below the 4 kW minimum all the time.
    entered = half.with_estimate(ParameterKey.HEATING_THRESHOLD, Estimate(15.0, Source.ENTERED))
    judged = verdict(summarize(history, entered, 0, 8 * DAY))
    # The 4 kW minimum is 0.57 of the 7 kW design load (0.2 kW/K over 35 K): a large boiler.
    assert ReasonCode.LOAD_BELOW_MIN_LARGE_BOILER in codes(judged)
    # Without a minimum power, or without any outdoor temperature, the load is unknown, but
    # not for the model's sake.
    no_power = rough.without(ParameterKey.BOILER_MIN_POWER, Source.ENTERED)
    missing = reason(verdict(summarize(history, no_power, 0, 8 * DAY)), ReasonCode.LOAD_UNKNOWN)
    assert missing.detail is None
    history.weather = Series()
    no_outdoor = reason(verdict(summarize(history, rough, 0, 8 * DAY)), ReasonCode.LOAD_UNKNOWN)
    assert no_outdoor.detail is None


def test_not_worth_it_needs_three_of_four_criteria_judged() -> None:
    """S-32: "not worth it" rests on at least 3 of the 4 criteria — starts, burn length,
    condensing, load — with a known input; with 2 it is "not enough data", saying how many were
    judged. A non-condensing boiler has 3 criteria and needs 2."""
    two = assess(10 * DAY, stats(1.0, 0.1), None, None, FLOW_SETPOINT)
    assert two.verdict is Verdict.NOT_ENOUGH_DATA
    assert reason(two, ReasonCode.CRITERIA_JUDGED).value == 2
    assert reason(two, ReasonCode.CRITERIA_JUDGED).limit == 3
    for condensing, load in ((Share(0.9, DAY), None), (None, Share(0.05, DAY))):
        three = assess(10 * DAY, stats(1.0, 0.1), condensing, load, FLOW_SETPOINT)
        assert three.verdict is Verdict.NOT_WORTH_IT
        assert ReasonCode.CRITERIA_JUDGED not in codes(three)
    # A value between "fine" and "problem" is judged all the same: 2.0 starts an hour, 65 %.
    between = assess(10 * DAY, stats(2.0, 0.1), Share(0.65, DAY), None, FLOW_SETPOINT)
    assert between.verdict is Verdict.NOT_WORTH_IT
    non_condensing = replace(FLOW_SETPOINT, condensing_boiler=False)
    enough = assess(10 * DAY, stats(1.0, 0.1), None, None, non_condensing)
    assert enough.verdict is Verdict.NOT_WORTH_IT  # starts and burn length: 2 of 3
    assert reason(enough, ReasonCode.LOAD_UNKNOWN).kind is ReasonKind.MISSING


def test_each_problem_reason_says_whether_this_release_changes_it() -> None:
    """S-22: every problem carries ``changed_by_control``: low condensing is changed where
    control sets the water temperature, not through a relay; frequent starts, the fuel lost to
    starts and a load below the minimum power with the boiler cycling fast are not improved by
    0.2.2's control. Other reasons carry nothing."""
    problems = (stats(4.5, 0.7), Share(0.2, DAY), Share(0.6, DAY))
    for options, condensing_changed in ((FLOW_SETPOINT, True), (RELAY, False)):
        result = assess(10 * DAY, *problems, options)
        changed = {r.code: r.changed_by_control for r in result.reasons}
        assert changed == {
            ReasonCode.FREQUENT_STARTS: False,
            ReasonCode.START_LOSS_HIGH: False,
            ReasonCode.LOW_CONDENSING: condensing_changed,
            ReasonCode.LOAD_BELOW_MIN_FAST_CYCLES: False,
        }
    fine = assess(10 * DAY, stats(1.0, 0.1), Share(0.9, DAY), Share(0.05, DAY), FLOW_SETPOINT)
    assert all(r.changed_by_control is None for r in fine.reasons)


def test_worth_it_only_from_a_problem_control_changes() -> None:
    """Answer K: "worth it" only from a problem 0.2.2's control changes. Frequent starts and
    costly starts alone: not worth it, both kept as "not changed". Low condensing on a
    flow-setpoint path: worth it; on the relay path: not."""
    cycling = assess(10 * DAY, stats(4.5, 0.7), Share(0.9, DAY), Share(0.05, DAY), FLOW_SETPOINT)
    assert cycling.verdict is Verdict.NOT_WORTH_IT
    for code in (ReasonCode.FREQUENT_STARTS, ReasonCode.START_LOSS_HIGH):
        found = reason(cycling, code)
        assert found.kind is ReasonKind.PROBLEM
        assert found.changed_by_control is False
    low = (stats(1.0, 0.1), Share(0.2, DAY), Share(0.05, DAY))
    assert assess(10 * DAY, *low, FLOW_SETPOINT).verdict is Verdict.WORTH_IT
    relay = assess(10 * DAY, *low, RELAY)
    assert relay.verdict is Verdict.NOT_WORTH_IT
    assert reason(relay, ReasonCode.LOW_CONDENSING).changed_by_control is False
    # Without knowing what control sets (the default), nothing is claimed changed.
    assert assess(10 * DAY, *low).verdict is Verdict.NOT_WORTH_IT


def test_without_a_flame_signal_the_verdict_says_so() -> None:
    """S-43: no burner signal mapped — the verdict stays "not enough data", with that reason,
    whatever else is known."""
    result = assess(
        10 * DAY, stats(4.5, 0.7), Share(0.2, DAY), Share(0.6, DAY), FLOW_SETPOINT,
        burner_signal=False,
    )  # fmt: skip
    assert result.verdict is Verdict.NOT_ENOUGH_DATA
    assert result.reasons == (Reason(ReasonCode.NO_BURNER_SIGNAL, ReasonKind.DATA),)


def test_the_load_share_uses_the_current_model_on_stored_days() -> None:
    """P-91: each day keeps seconds per whole °C of outdoor temperature (−30…+30 °C, the ends
    clamped), not a share computed with the model of its day; the load share is computed from
    them with the model and minimum power of now — a later measured loss changes it for every
    stored day. Days stored before, without it, are left out of the load criterion."""
    from custom_components.vtherm_smart_boiler.core.daily import (
        DaySummary,
        outdoor_distribution,
        verdict_over_days,
    )
    from custom_components.vtherm_smart_boiler.core.parameters import (
        Estimate,
        ParameterKey,
        ParameterSet,
        Source,
    )
    from custom_components.vtherm_smart_boiler.core.verdict import LoadBasis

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

    def verdict_with(loss: float, kept: list[DaySummary]):
        basis = LoadBasis.from_parameters(parameters(loss))
        return verdict_over_days(kept, FLOW_SETPOINT, load=basis)

    # 0.2 kW/K: 3 kW at 0 °C, 1 kW at 10 °C — below the 2.5 kW minimum at 10 °C, the band the
    # average season holds 955 hours in against 1,553 at 0 °C; the minimum is 2.5 / 7 of the
    # design load (0.2 kW/K over 20 − (−15) K).
    below = reason(verdict_with(0.2, days), ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER)
    assert below.min_to_design == pytest.approx(2.5 / 7)
    assert below.value == pytest.approx(955 / (1553 + 955))
    # The same stored days with a larger loss: 5 kW at 10 °C, never below.
    rarely = reason(verdict_with(0.5, days), ReasonCode.LOAD_RARELY_BELOW_MIN_POWER)
    assert rarely.value == pytest.approx(0.0)
    # Days stored before the distribution was kept count for everything but the load.
    old = [replace(d, outdoor_s=None) for d in days]
    unknown = verdict_with(0.2, old)
    assert reason(unknown, ReasonCode.LOAD_UNKNOWN).kind is ReasonKind.MISSING
    assert unknown.verdict is Verdict.NOT_WORTH_IT  # starts, start loss, condensing: 3 judged
    mixed = [*old[:5], *days[5:]]
    assert reason(verdict_with(0.2, mixed), ReasonCode.LOAD_OFTEN_BELOW_MIN_POWER).value == (
        pytest.approx(955 / (1553 + 955))
    )
    # A stored day round-trips its distribution; an old stored day reads none.
    assert DaySummary.from_dict(days[0].to_dict()) == days[0]
    legacy = {k: v for k, v in days[0].to_dict().items() if k != "outdoor_s"}
    assert DaySummary.from_dict(legacy).outdoor_s is None


def test_low_condensing_not_changed_says_why_for_the_path() -> None:
    """Y4 (the Y3 carry-over): where control does not set the water temperature — a relay, or
    no water-temperature control — low condensing is "not changed" for that reason, not for
    anything planned later: its ``detail`` says so. Where control sets the water, and for
    the cycling problems, no such detail."""
    low = (stats(1.0, 0.1), Share(0.2, DAY), Share(0.05, DAY))
    relay = reason(assess(10 * DAY, *low, RELAY), ReasonCode.LOW_CONDENSING)
    assert (relay.changed_by_control, relay.detail) == (False, WATER_NOT_CONTROLLED)
    unknown = reason(assess(10 * DAY, *low), ReasonCode.LOW_CONDENSING)
    assert unknown.detail == WATER_NOT_CONTROLLED
    water = reason(assess(10 * DAY, *low, FLOW_SETPOINT), ReasonCode.LOW_CONDENSING)
    assert (water.changed_by_control, water.detail) == (True, None)
    cycling = assess(10 * DAY, stats(4.5, 0.7), Share(0.9, DAY), Share(0.05, DAY), RELAY)
    assert reason(cycling, ReasonCode.FREQUENT_STARTS).detail is None


# --- P-115: the verdict's precedence, as a table -------------------------------------------------
# Several findings at once, and what wins: no flame signal, then too little data, then a problem
# control changes, then too few criteria judged, then "not worth it". The table the split of
# ``assess`` must keep green; each reason as (code, kind, changed by control, detail), in order.

_NON_CONDENSING = VerdictOptions(condensing_boiler=False, control_sets_water=True)
P, F, M, D = ReasonKind.PROBLEM, ReasonKind.FINE, ReasonKind.MISSING, ReasonKind.DATA
I = ReasonKind.INFO  # noqa: E741
C = ReasonCode

VERDICT_PRECEDENCE = [
    (
        "no flame signal beats short monitoring and problems",
        {
            "days": 2,
            "heating": stats(5.0, 0.9, burns=3),
            "condensing": 0.1,
            "load": 0.9,
            "burner": False,
        },
        Verdict.NOT_ENOUGH_DATA,
        [(C.NO_BURNER_SIGNAL, D, None, None)],
    ),
    (
        "too few days beat a problem control changes",
        {"days": 3, "heating": stats(5.0, 0.9), "condensing": 0.1, "load": 0.9},
        Verdict.NOT_ENOUGH_DATA,
        [(C.MONITORED_DAYS, D, None, None), (C.HEATING_BURNS, D, None, None)],
    ),
    (
        "too few burns, the days enough",
        {"days": 10, "heating": stats(5.0, 0.9, burns=5), "condensing": 0.1},
        Verdict.NOT_ENOUGH_DATA,
        [(C.MONITORED_DAYS, D, None, None), (C.HEATING_BURNS, D, None, None)],
    ),
    (
        "a problem control changes beats too few criteria judged",
        {"days": 10, "heating": stats(2.0, 0.3), "condensing": 0.1},
        Verdict.WORTH_IT,
        [
            (C.START_LOSS_LOW, F, None, None),
            (C.LOW_CONDENSING, P, True, None),
            (C.LOAD_UNKNOWN, M, None, None),
        ],
    ),
    (
        "problems control does not change, enough criteria judged",
        {"days": 10, "heating": stats(5.0, 0.9), "condensing": 0.9, "load": 0.5},
        Verdict.NOT_WORTH_IT,
        [
            (C.FREQUENT_STARTS, P, False, None),
            (C.START_LOSS_HIGH, P, False, None),
            (C.GOOD_CONDENSING, F, None, None),
            (C.LOAD_BELOW_MIN_FAST_CYCLES, P, False, None),
        ],
    ),
    (
        "low condensing on the relay path is not control's to change",
        {"days": 10, "heating": stats(1.0, 0.1), "condensing": 0.1, "load": 0.05, "options": RELAY},
        Verdict.NOT_WORTH_IT,
        [
            (C.FEW_STARTS, F, None, None),
            (C.START_LOSS_LOW, F, None, None),
            (C.LOW_CONDENSING, P, False, WATER_NOT_CONTROLLED),
            (C.LOAD_RARELY_BELOW_MIN_POWER, F, None, None),
        ],
    ),
    (
        "too few criteria judged: named first",
        {"days": 10, "heating": stats(2.0, 0.3)},
        Verdict.NOT_ENOUGH_DATA,
        [
            (C.CRITERIA_JUDGED, D, None, None),
            (C.START_LOSS_LOW, F, None, None),
            (C.CONDENSING_UNKNOWN, M, None, None),
            (C.LOAD_UNKNOWN, M, None, None),
        ],
    ),
    (
        "a boiler not built to condense: two of three criteria",
        {"days": 10, "heating": stats(2.0, 0.3), "condensing": 0.1, "options": _NON_CONDENSING},
        Verdict.NOT_WORTH_IT,
        [(C.START_LOSS_LOW, F, None, None), (C.LOAD_UNKNOWN, M, None, None)],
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
        Verdict.NOT_WORTH_IT,
        [
            (C.START_LOSS_LOW, F, None, None),
            (C.CONDENSING_UNKNOWN, M, None, None),
            (C.LOAD_OFTEN_BELOW_MIN_POWER, I, None, None),
        ],
    ),
    (
        "a load model from rule-of-thumb values only is named",
        {"days": 10, "heating": stats(1.0, 0.1), "condensing": 0.9, "estimate_only": True},
        Verdict.NOT_WORTH_IT,
        [
            (C.FEW_STARTS, F, None, None),
            (C.START_LOSS_LOW, F, None, None),
            (C.GOOD_CONDENSING, F, None, None),
            (C.LOAD_UNKNOWN, M, None, ESTIMATE_ONLY),
        ],
    ),
    (
        "a load between rarely and often: judged, no reason",
        {"days": 10, "heating": stats(1.0, 0.1), "condensing": 0.9, "load": 0.2},
        Verdict.NOT_WORTH_IT,
        [
            (C.FEW_STARTS, F, None, None),
            (C.START_LOSS_LOW, F, None, None),
            (C.GOOD_CONDENSING, F, None, None),
        ],
    ),
    (
        "the starts unknown: not judged, three of four enough",
        {
            "days": 10,
            "heating": replace(stats(1.0, 0.1), active_s=0.0),
            "condensing": 0.9,
            "load": 0.05,
        },
        Verdict.NOT_WORTH_IT,
        [
            (C.START_LOSS_LOW, F, None, None),
            (C.GOOD_CONDENSING, F, None, None),
            (C.LOAD_RARELY_BELOW_MIN_POWER, F, None, None),
        ],
    ),
    (
        "all fine",
        {"days": 10, "heating": stats(1.0, 0.1), "condensing": 0.9, "load": 0.05},
        Verdict.NOT_WORTH_IT,
        [
            (C.FEW_STARTS, F, None, None),
            (C.START_LOSS_LOW, F, None, None),
            (C.GOOD_CONDENSING, F, None, None),
            (C.LOAD_RARELY_BELOW_MIN_POWER, F, None, None),
        ],
    ),
]


@pytest.mark.parametrize(
    ("given", "verdict", "reasons"),
    [row[1:] for row in VERDICT_PRECEDENCE],
    ids=[row[0] for row in VERDICT_PRECEDENCE],
)
def test_the_precedence_of_the_verdict(given: dict, verdict: Verdict, reasons: list[tuple]) -> None:
    """P-115: the verdict and exactly these reasons, in this order, for each set of findings."""
    condensing = given.get("condensing")
    load = given.get("load")
    result = assess(
        given["days"] * DAY,
        given["heating"],
        None if condensing is None else Share(condensing, given.get("condensing_s", DAY)),
        None if load is None else Share(load, DAY),
        given.get("options", FLOW_SETPOINT),
        load_estimate_only=given.get("estimate_only", False),
        burner_signal=given.get("burner", True),
    )
    assert result.verdict is verdict
    assert [(r.code, r.kind, r.changed_by_control, r.detail) for r in result.reasons] == reasons


def test_the_stored_load_share_counts_heating_season_time_only() -> None:
    """TB-24 (P-91): an hour each at 0, 10 and 20 °C, the season below 15 °C, the load equal to
    the 1.5 kW minimum at 7.5 °C: the hour at 20 °C is outside the season; the hour at 10 °C is
    below it, weighed by its band's 955 hours of the average season against the 0 °C band's
    1,553 (2026-11-30)."""
    from custom_components.vtherm_smart_boiler.core.season import (
        banded_load_share,
        reference_weights,
    )

    weights, _ = reference_weights([])
    model = LoadModel(loss_coefficient=0.2, heating_threshold=15.0)
    share = banded_load_share(((0, HOUR), (10, HOUR), (20, HOUR)), model, 1.5, weights)
    assert (share.value, share.basis_s) == (pytest.approx(955 / (1553 + 955)), 2 * HOUR)
    assert banded_load_share(((15, HOUR),), model, 1.5, weights).value is None


# --- Mutation testing (2026-10-12): exact limits, criteria counted once, data limits --------------


def test_the_load_share_at_its_exact_bounds() -> None:
    """Negative: outdoor exactly at the heating threshold is outside the season; exactly at the
    crossover the load equals the minimum power, not below it; a warm or unknown stretch first
    does not end the count; one second of season is a basis already."""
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
    stored = ((20, HOUR), (15, HOUR), (10, HOUR), (12, HOUR))
    share = banded_load_share(stored, model, 2.5, weights)  # 10 and 12 °C: one band
    assert (share.value, share.basis_s) == (pytest.approx(0.5), 2 * HOUR)
    assert banded_load_share(((0, 1.0),), model, 2.5, weights) == Share(0.0, 1.0)


def test_exactly_enough_data_is_enough() -> None:
    """Negative: exactly 90 % of the monitoring days, exactly the burns needed and exactly ten
    hours of a known return are enough — the verdict is not held back at its own limits."""
    options = replace(RELAY, min_days=10.0)  # 90 % of it: 9 days
    result = assess(
        9 * DAY, stats(1.0, 0.1, burns=20), Share(0.2, 10 * HOUR), Share(0.05, DAY), options
    )
    assert result.verdict is Verdict.NOT_WORTH_IT
    assert ReasonCode.LOW_CONDENSING in codes(result)


_UNKNOWN_STARTS = replace(stats(1.0, 0.1), active_s=0.0)  # no heating hour: starts unknown
_RELAY_NON_CONDENSING = replace(RELAY, condensing_boiler=False)

CRITERIA_COUNTED = [
    ("the starts unknown", _UNKNOWN_STARTS, None, None, RELAY, 1, 3),
    ("frequent starts, costly starts", stats(5.0, 0.9), None, None, RELAY, 2, 3),
    ("low condensing", _UNKNOWN_STARTS, 0.2, None, RELAY, 2, 3),
    ("good condensing", _UNKNOWN_STARTS, 0.9, None, RELAY, 2, 3),
    ("condensing in between", _UNKNOWN_STARTS, 0.6, None, RELAY, 2, 3),
    ("load often below", _UNKNOWN_STARTS, None, 0.5, RELAY, 2, 3),
    ("load rarely below", _UNKNOWN_STARTS, None, 0.05, RELAY, 2, 3),
    ("load in between", _UNKNOWN_STARTS, None, 0.2, RELAY, 2, 3),
    ("not built to condense", _UNKNOWN_STARTS, 0.2, None, _RELAY_NON_CONDENSING, 1, 2),
]


@pytest.mark.parametrize(
    ("heating", "condensing", "load", "options", "judged", "needed"),
    [row[1:] for row in CRITERIA_COUNTED],
    ids=[row[0] for row in CRITERIA_COUNTED],
)
def test_each_criterion_judged_counts_once(
    heating: CycleStats,
    condensing: float | None,
    load: float | None,
    options: VerdictOptions,
    judged: int,
    needed: int,
) -> None:
    """Negative (S-32): a criterion judged counts once, whatever it found; an unknown one, or
    condensing on a boiler not built to condense, not at all — one too many and "not worth it"
    would rest on too few criteria."""
    result = assess(
        10 * DAY,
        heating,
        None if condensing is None else Share(condensing, DAY),
        None if load is None else Share(load, DAY),
        options,
        load_estimate_only=False,
    )
    assert result.verdict is Verdict.NOT_ENOUGH_DATA
    assert result.reasons[0] == Reason(ReasonCode.CRITERIA_JUDGED, ReasonKind.DATA, judged, needed)


CRITERIA_LIMITS = [
    (
        "starts at 3 and condensing at its low limit not problems; the loss and the load are",
        stats(3.0, 0.5, mean_burn_s=303.0),  # 3.2 s per start over 303 + 17 s: exactly 1 %
        0.5,
        0.3,
        (
            Reason(
                ReasonCode.START_LOSS_HIGH,
                ReasonKind.PROBLEM,
                0.01,
                0.01,
                changed_by_control=False,
                very_short_share=0.0,
                short_share=0.5,
            ),
            Reason(ReasonCode.SOME_CONDENSING, ReasonKind.INFO, 0.5, 0.9),
            Reason(
                ReasonCode.LOAD_BELOW_MIN_FAST_CYCLES,
                ReasonKind.PROBLEM,
                0.3,
                0.3,
                changed_by_control=False,
            ),
        ),
    ),
    (
        "few starts, the loss just under its limit and good condensing at the limit fine; load "
        "at the rare limit not",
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
            Reason(ReasonCode.GOOD_CONDENSING, ReasonKind.FINE, 0.9, 0.9),
        ),
    ),
    (
        "inside the limits: each value with its limit",
        stats(2.0, 0.1),
        0.2,
        0.05,
        (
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
                changed_by_control=False,
                detail=WATER_NOT_CONTROLLED,
            ),
            Reason(ReasonCode.LOAD_RARELY_BELOW_MIN_POWER, ReasonKind.FINE, 0.05, 0.1),
        ),
    ),
]


@pytest.mark.parametrize(
    ("heating", "condensing", "load", "reasons"),
    [row[1:] for row in CRITERIA_LIMITS],
    ids=[row[0] for row in CRITERIA_LIMITS],
)
def test_each_criterion_at_its_exact_limit(
    heating: CycleStats, condensing: float, load: float, reasons: tuple[Reason, ...]
) -> None:
    """Negative: at exactly its limit a value falls on the documented side — starts above 3 an
    hour, a start loss from 1 %, a load from 30 % on are problems (the load because the boiler
    cycles fast); few starts up to 1.5, good condensing from 90 % (gas), a load below 10 % fine;
    condensing between 50 % and the goal is information — and every reason carries value and
    limit."""
    result = assess(10 * DAY, heating, Share(condensing, DAY), Share(load, DAY), RELAY)
    assert result.verdict is Verdict.NOT_WORTH_IT
    assert result.reasons == reasons


# --- 2026-11-30: the verdict on the published evidence -----------------------------------------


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
    control does not improve where the minimum is half the design load or more (Bennett and
    Elwell 2020: a plant size ratio above 3) — named first — or where the boiler starts often or
    its starts cost much (HEM-VAL-05). The minimum against the design load is shown beside."""
    calm = stats(1.0, 0.1)
    fine = (Share(0.9, DAY), Share(0.4, DAY))
    info = reason(
        assess(10 * DAY, calm, *fine, RELAY, min_to_design=0.3), C.LOAD_OFTEN_BELOW_MIN_POWER
    )
    assert (info.kind, info.min_to_design, info.changed_by_control) == (I, 0.3, None)
    large = assess(10 * DAY, calm, *fine, RELAY, min_to_design=0.5)
    found = reason(large, C.LOAD_BELOW_MIN_LARGE_BOILER)
    assert (found.kind, found.value, found.limit) == (P, 0.4, 0.3)
    assert (found.changed_by_control, found.min_to_design) == (False, 0.5)
    assert large.verdict is Verdict.NOT_WORTH_IT
    for cycling in (stats(3.5, 0.1), stats(1.0, 0.9)):
        fast = assess(10 * DAY, cycling, *fine, RELAY, min_to_design=0.3)
        assert reason(fast, C.LOAD_BELOW_MIN_FAST_CYCLES).kind is P
    both = assess(10 * DAY, stats(3.5, 0.9), *fine, RELAY, min_to_design=0.6)
    assert C.LOAD_BELOW_MIN_LARGE_BOILER in codes(both)
    assert C.LOAD_BELOW_MIN_FAST_CYCLES not in codes(both)
    # Rarely below: fine whatever the ratio; the ratio unknown: information only.
    rarely = assess(10 * DAY, calm, Share(0.9, DAY), Share(0.05, DAY), RELAY, min_to_design=0.6)
    assert reason(rarely, C.LOAD_RARELY_BELOW_MIN_POWER).min_to_design == 0.6
    unknown = assess(10 * DAY, calm, *fine, RELAY)
    assert reason(unknown, C.LOAD_OFTEN_BELOW_MIN_POWER).min_to_design is None


def test_good_condensing_follows_the_fuel_and_shows_the_mean_return() -> None:
    """Butcher 2004 (BNL): good condensing from 90 % on gas — and where the fuel is not said —
    85 % on LPG, 75 % on oil. The mean return during heating burns beside each condensing
    reason (SAP 10.2, Tables D1–D3)."""
    from custom_components.vtherm_smart_boiler.core.verdict import good_condensing_for

    assert good_condensing_for("gas") == 0.9
    assert good_condensing_for("lpg") == 0.85
    assert good_condensing_for("oil") == 0.75
    for source in ("other", None, "electric"):
        assert good_condensing_for(source) == 0.9
    calm = stats(1.0, 0.1)
    oil = replace(RELAY, good_condensing_share=good_condensing_for("oil"))
    for share, options, code, kind in (
        (0.8, RELAY, C.SOME_CONDENSING, I),
        (0.8, oil, C.GOOD_CONDENSING, F),
        (0.3, RELAY, C.LOW_CONDENSING, P),
    ):
        result = assess(10 * DAY, calm, Share(share, DAY), None, options, mean_return=47.5)
        found = reason(result, code)
        assert (found.kind, found.mean_return) == (kind, 47.5)
        assert found.limit == (0.5 if kind is P else options.good_condensing_share)


def test_a_verdict_is_provisional_until_21_heating_days() -> None:
    """The TEST trial of heat-loss meters (2022): 7 days of data scatter ±33 %, 21 about 15 %;
    a verdict on fewer than 21 days with heating is provisional, and so is one whose days were
    not counted; and one that has seen less than 60 % of its reference season, or no season at
    all (the owner's decision of 2026-11-30). "Not enough data" is never provisional."""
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
        assert result.verdict is Verdict.NOT_WORTH_IT
        assert (result.provisional, result.heating_days) == (provisional, days)
    assert (result.season_unseen, result.season_reference) == (0.41, "average_climate")
    worth = assess(10 * DAY, stats(1.0, 0.1), Share(0.2, DAY), None, FLOW_SETPOINT, heating_days=9)
    assert (worth.verdict, worth.provisional) == (Verdict.WORTH_IT, True)
    short = assess(3 * DAY, *good, heating_days=3, season=seen)
    assert (short.verdict, short.provisional, short.heating_days, short.season_unseen) == (
        Verdict.NOT_ENOUGH_DATA,
        False,
        3,
        0.4,
    )
    judged = assess(10 * DAY, stats(1.0, 0.1), None, None, heating_days=25, season=seen)
    assert (judged.verdict, judged.provisional) == (Verdict.NOT_ENOUGH_DATA, False)


def test_the_weathers_criteria_are_judged_as_over_the_season() -> None:
    """With a season, the starts, the start loss, the condensing share and the mean return are
    the season's; the data's sufficiency and the shares beside the loss stay the window's; the
    condensing share keeps the window's basis (10 hours at least)."""
    window = stats(1.0, 0.1)  # few starts, cheap starts, as measured
    season = Season(SeasonReference.OWN_YEAR, 0.1, 3.5, 0.015, 0.3, 58.0)
    result = assess(10 * DAY, window, Share(0.95, DAY), None, RELAY, heating_days=25, season=season)
    assert reason(result, C.FREQUENT_STARTS).value == 3.5
    loss = reason(result, C.START_LOSS_HIGH)
    assert (loss.value, loss.short_share) == (0.015, 0.1)
    low = reason(result, C.LOW_CONDENSING)
    assert (low.value, low.mean_return) == (0.3, 58.0)
    hours = assess(10 * DAY, window, Share(0.95, HOUR), None, RELAY, season=season)
    assert C.CONDENSING_UNKNOWN in codes(hours)


# --- I13.4: the boiler's outputs against the house's design load -----------------------------


def _with(**values: Estimate) -> ParameterSet:
    parameters = ParameterSet()
    for key, estimate in values.items():
        parameters = parameters.with_estimate(ParameterKey(key), estimate)
    return parameters


def test_the_sizing_shows_both_outputs_and_the_design_load() -> None:
    """The boiler's 4 and 25 kW against a design load of 0.25 kW/K over 20 − (−15) K: 8.75 kW
    at −15 °C, the defaults of the design and indoor temperatures."""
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
    boiler's output is shown alone."""
    sizing = Sizing.from_parameters(
        _with(
            boiler_min_power=Estimate(4.0, Source.ENTERED),
            loss_coefficient=Estimate(0.25, Source.MEASURED, 0.3),
        )
    )
    assert sizing == Sizing(4.0, None, None, None)
    assert sizing is not None
    assert sizing.min_to_design is None
    assert Sizing(4.0, None, 0.0, -15.0).min_to_design is None  # no load to compare with


def test_no_sizing_without_any_of_them() -> None:
    assert Sizing.from_parameters(ParameterSet()) is None
    assert assess(10 * DAY, stats(1.0, 0.1), None, None).sizing is None
